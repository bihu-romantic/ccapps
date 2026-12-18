import { createApp } from 'vue'
import App from './App.vue'
import { createPinia } from "pinia";
import { i18n } from '@/i18n/i18n.js'

// 指标编码保持不变，仅翻译当前页面的显示名称。
for (const [name, measure] of Object.entries(window.measures || {})) {
  const key = `measure.${name}`;
  if (i18n.global.te(key)) measure.label = i18n.global.t(key);
}

const app = createApp(App);
app.use(i18n);
app.use(createPinia());
if (import.meta.env.DEV) {
  app.config.devtools = true;
  app.config.performance = true;
}
app.mount('#app');
