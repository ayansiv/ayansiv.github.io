const model = "https://huggingface.co/Xenova/distilgpt2/resolve/a41c10485c18a64b6606729b6a082330cbd8f49e/";
const runtime = "https://cdn.jsdelivr.net/npm/onnxruntime-web@1.21.0/dist/";

async function download(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error("The language model download failed.");
  return response;
}

async function loadWeights() {
  // Use the pinned URL as the cache key even when the Hub redirects the fetch.
  const url = model + "onnx/decoder_model_merged.onnx";
  const cache = await self.caches?.open("hijinks-distilgpt2-v1").catch(() => null);
  const hit = await cache?.match(url).catch(() => null);
  if (hit) return hit.arrayBuffer();
  const response = await download(url);
  if (cache) {
    // Run from the network stream while its clone is saved for future visits.
    void cache.put(url, response.clone()).then(() => Promise.all([
      cache.delete(model + "onnx/decoder_model.onnx"),
      cache.delete(model + "onnx/decoder_model_quantized.onnx")
    ])).catch(() => {});
  }
  return response.arrayBuffer();
}

async function loadTokenizer() {
  const [{ Tokenizer }, configuration, options] = await Promise.all([
    import("https://cdn.jsdelivr.net/npm/@huggingface/tokenizers@0.2.0/dist/tokenizers.min.mjs"),
    download(model + "tokenizer.json").then(r => r.json()),
    download(model + "tokenizer_config.json").then(r => r.json())
  ]);
  return new Tokenizer(configuration, options);
}

async function loadModel() {
  const [tokenizer, ort, weights] = await Promise.all([
    loadTokenizer(),
    import(runtime + "ort.wasm.min.mjs"),
    loadWeights()
  ]);
  ort.env.wasm.numThreads = 1;
  ort.env.wasm.wasmPaths = runtime;
  const session = await ort.InferenceSession.create(weights, { executionProviders: ["wasm"] });
  const cacheInputs = session.inputNames.filter(name => name.startsWith("past_key_values."));
  const emptyPast = new ort.Tensor("float32", new Float32Array(0), [1, 12, 0, 64]);
  return { tokenizer, ort, session, cacheInputs, emptyPast, previousIds: [], past: {} };
}

// Cache tensors have shape [1, heads, positions, head width]. When typing
// changes the last token, retain only the matching positions in each head.
function prefixTensor(ort, tensor, length) {
  const [, heads, positions, width] = tensor.dims;
  if (length === positions) return tensor;
  const stride = length * width;
  const data = new Float32Array(heads * stride);
  for (let head = 0; head < heads; head++) {
    const start = head * positions * width;
    data.set(tensor.data.subarray(start, start + stride), head * stride);
  }
  return new ort.Tensor("float32", data, [1, heads, length, width]);
}

async function predict(state, ids) {
  const { ort, session, cacheInputs, previousIds, past } = state;
  let prefix = 0;
  // At least one token must run to produce the final logits.
  while (prefix < ids.length - 1 && ids[prefix] === previousIds[prefix]) prefix++;
  const suffix = ids.slice(prefix);
  const feeds = {
    input_ids: new ort.Tensor("int64", BigInt64Array.from(suffix, BigInt), [1, suffix.length]),
    attention_mask: new ort.Tensor("int64", new BigInt64Array(ids.length).fill(1n), [1, ids.length]),
    use_cache_branch: new ort.Tensor("bool", Uint8Array.of(prefix > 0), [1])
  };
  for (const name of cacheInputs) {
    feeds[name] = prefix ? prefixTensor(ort, past[name], prefix) : state.emptyPast;
  }
  const outputs = await session.run(feeds);
  state.previousIds = ids;
  for (const name of cacheInputs) {
    past[name]?.dispose();
    past[name] = outputs[name.replace("past_key_values.", "present.")];
  }
  return outputs.logits;
}

function distribution(logits, tokenizer) {
  const count = 32;
  let maximum = -Infinity;
  const top = [];
  for (let id = 0; id < logits.length; id++) {
    if (logits[id] > maximum) maximum = logits[id];
    if (top.length === count && logits[id] <= logits[top[count - 1]]) continue;
    top.push(id);
    top.sort((a,b) => logits[b] - logits[a]);
    if (top.length > count) top.pop();
  }
  let sum = 0;
  for (const logit of logits) sum += Math.exp(logit - maximum);
  return top.map(id => {
    const text = tokenizer.decode([id], { skip_special_tokens: false, clean_up_tokenization_spaces: false });
    return [text, Math.exp(logits[id] - maximum) / sum];
  });
}

async function nextTokens(state, text) {
  // GPT-2 has 1,024 learned positions. Preserve whitespace when tokenizing.
  const ids = state.tokenizer.encode(text).ids.slice(-1024);
  if (!ids.length) ids.push(50256);
  const logits = await predict(state, ids);
  try {
    const last = logits.data.subarray(-logits.dims[2]);
    return distribution(last, state.tokenizer);
  } finally {
    logits.dispose();
  }
}

function reportError(error) {
  self.postMessage({error: error.message || "The model could not run."});
}

async function start() {
  const state = await loadModel();
  self.onmessage = ({data: text}) => {
    nextTokens(state, text).then(tokens => self.postMessage({tokens}), reportError);
  };
  self.postMessage({ready: true});
}
start().catch(reportError);
