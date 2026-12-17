const sharedConfig = require("tailwind-config-custom/tailwind.config.js");

module.exports = {
  presets: [sharedConfig],
  content: { ...sharedConfig.content, files: [...sharedConfig.content.files, "../apps/admin/src/**/*.{ts,tsx}"] },
};
