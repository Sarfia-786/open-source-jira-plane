const fs = require("node:fs");
const ts = require("typescript");

// Run the actual stores under Node. Mirror Vite's public env lookup in these CommonJS tests.
require.extensions[".ts"] = (module, filename) => {
  const source = fs.readFileSync(filename, "utf8").replaceAll("import.meta.env.NEXT_PUBLIC_", "process.env.NEXT_PUBLIC_");
  const { outputText } = ts.transpileModule(source, {
    fileName: filename,
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020, esModuleInterop: true },
  });
  module._compile(outputText, filename);
};
