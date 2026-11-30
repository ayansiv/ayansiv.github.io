const model = "https://huggingface.co/Xenova/distilgpt2/resolve/a41c10485c18a64b6606729b6a082330cbd8f49e/";
const runtime = "https://cdn.jsdelivr.net/npm/onnxruntime-web@1.21.0/dist/";
let modelPromise;

async function download(url, keep = false) {
  // Cache Storage also retains the model when the Hub redirects to an expiring URL.
  let cache;
  if (keep && self.caches) {
    cache = await caches.open("hijinks-distilgpt2-v1").catch(() => null);
    const hit = await cache?.match(url).catch(() => null);
    if (hit) return hit;
  }
  const response = await fetch(url);
  if (!response.ok) throw new Error("The language model download failed.");
  if (cache) await cache.put(url, response.clone()).catch(() => {});
  return response;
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
  self.postMessage({status: "Loading model (84 MB)…"});
  const [tokenizer, ort, weights] = await Promise.all([
    loadTokenizer(),
    import(runtime + "ort.wasm.min.mjs"),
    download(model + "onnx/decoder_model_quantized.onnx", true).then(r => r.arrayBuffer())
  ]);
  ort.env.wasm.numThreads = 1;
  ort.env.wasm.wasmPaths = runtime;
  const session = await ort.InferenceSession.create(weights, { executionProviders: ["wasm"] });
  return { tokenizer, ort, session };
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

self.onmessage = async ({data: text}) => {
  try {
    modelPromise ??= loadModel().catch(error => { modelPromise = null; throw error; });
    const {tokenizer, ort, session} = await modelPromise;
    self.postMessage({status: "Computing probabilities…"});
    // GPT-2 has 1,024 learned positions. Preserve whitespace when tokenizing.
    const ids = tokenizer.encode(text).ids.slice(-1024);
    if (!ids.length) ids.push(50256);
    const shape = [1, ids.length];
    const feeds = {
      input_ids: new ort.Tensor("int64", BigInt64Array.from(ids, BigInt), shape),
      attention_mask: new ort.Tensor("int64", new BigInt64Array(ids.length).fill(1n), shape)
    };
    const {logits} = await session.run(feeds, ["logits"]);
    try {
      const last = logits.data.subarray(-logits.dims[2]);
      self.postMessage({tokens: distribution(last, tokenizer)});
    } finally {
      logits.dispose();
    }
  } catch (error) {
    self.postMessage({error: error.message || "The model could not run."});
  }
};
