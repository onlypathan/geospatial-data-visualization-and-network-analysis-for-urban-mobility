import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";

// base "./" makes every asset and data path relative, so the build works on any
// GitHub Pages URL (https://<user>.github.io/<repo>/) without editing this file.
export default defineConfig({
  plugins: [vue()],
  base: "./",
  build: { chunkSizeWarningLimit: 3000 },
});
