(() => {
  const slider = document.getElementById("interpolation");
  const chart = document.getElementById("prediction-chart");
  const probe = document.getElementById("probe");
  const smoothDot = document.getElementById("smooth-dot");
  const jumpDot = document.getElementById("jump-dot");
  const traceWidth = document.getElementById("trace-width");
  // These coordinates belong to the two schematic curves in the SVG.
  const smooth = document.getElementById("smooth-curve");
  const jump = document.getElementById("jump-curve");
  const start = smooth.getPointAtLength(0);
  const end = smooth.getPointAtLength(smooth.getTotalLength());
  const boundary = chart.querySelector(".boundary").getPointAtLength(0).x;

  function drawProbe() {
    const fraction = slider.valueAsNumber / 100;
    const position = smooth.getPointAtLength(fraction * smooth.getTotalLength());
    const beyond = position.x >= boundary;
    probe.setAttribute("transform", "translate(" + position.x + " 0)");
    smoothDot.setAttribute("cy", position.y);
    jumpDot.setAttribute("cy", jump.getPointAtLength(beyond ? jump.getTotalLength() : 0).y);
    traceWidth.setAttribute("width", position.x - traceWidth.x.baseVal.value);
    slider.setAttribute("aria-valuetext", beyond
      ? "cross a reference class boundary"
      : "within the mesa-optimizer’s implicit reference class");
  }

  function scrub(event) {
    const point = new DOMPoint(event.clientX, event.clientY).matrixTransform(chart.getScreenCTM().inverse());
    slider.value = String(Math.round(100 * (point.x - start.x) / (end.x - start.x)));
    drawProbe();
  }
  chart.addEventListener("pointerdown", event => {
    if (!event.isPrimary || event.button !== 0) return;
    chart.setPointerCapture(event.pointerId);
    scrub(event);
  });
  chart.addEventListener("pointermove", event => {
    if (chart.hasPointerCapture(event.pointerId)) scrub(event);
  });
  slider.addEventListener("input", drawProbe);
  slider.hidden = false;
  probe.removeAttribute("visibility");
  drawProbe();
})();
