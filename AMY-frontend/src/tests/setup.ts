// jsdom has no canvas: make getContext report "unavailable" quietly.
// The playground engine and sprites skip drawing when there is no context.
HTMLCanvasElement.prototype.getContext = (() => null) as typeof HTMLCanvasElement.prototype.getContext;
window.scrollTo = () => undefined;
