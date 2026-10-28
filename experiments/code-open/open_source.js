process.once("message", ({ source, tools }) => {
  const messageOf = (error) => error && typeof error === "object" && "message" in error ? String(error.message) : String(error);
  // The program ends with its outcome; the host also kills its process group when it returns.
  const end = (message) => process.send(message, () => process.exit(0));
  const fail = (error) => end({ type: "fail", message: messageOf(error) });
  const show = (value) => typeof value === "string" ? value : require("node:util").inspect(value, { depth: 4 });
  const print = (...values) => process.send({ type: "print", text: values.map(show).join(" ") });
  console.log = console.info = console.warn = console.error = print;
  let count = 0;
  const pending = new Map();
  process.on("message", (message) => {
    const resolve = pending.get(message.index);
    pending.delete(message.index);
    if (resolve) resolve(message.result);
  });
  const call = (tool, args) => new Promise((resolve) => {
    const index = ++count;
    pending.set(index, resolve);
    process.send({ type: "call", index, tool, args });
  });
  const AsyncFunction = (async () => {}).constructor;
  let program;
  try {
    program = new AsyncFunction("tools", "print", "require", source);
  } catch (error) {
    return fail(error);
  }
  program(Object.fromEntries(tools.map((tool) => [tool, (args) => call(tool, args)])), print, require).then((value) => {
    let json;
    try {
      json = value === undefined ? undefined : JSON.stringify(value);
    } catch (error) {
      json = show(value);
    }
    end({ type: "done", json });
  }, fail);
});
