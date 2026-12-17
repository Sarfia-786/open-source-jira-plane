const sharedConfig = require("tailwind-config-custom/tailwind.config.js");

module.exports = {
  presets: [sharedConfig],
  content: { ...sharedConfig.content, files: [...sharedConfig.content.files, "../admin/src/**/*.{ts,tsx}"] },
};
