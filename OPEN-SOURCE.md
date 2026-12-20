# 开源项目怎么用

## explainer-video（画风模板）

- **是什么**：132 个纯代码讲解视频画风模板（Canvas / Three.js / WebGL 等）。
- **上游**：https://github.com/doorlessai/explainer-video
- **许可**：MIT。见 `licenses/explainer-video-MIT.txt`。
- **本工具包怎么用**：只当**画风来源**（色板、材质、线条、角色样子）。`assets/palettes/` 与 `assets/manifest.json` 来自各模板 `style.json`。不要把 `demo/` 样片剧情当成分镜脚本。
- **desktop-stickman-studio 运行时**：`assets/runtimes/desktop-stickman-studio/` 提供可调用绘制元件；色板来自该模板 `style.json`，绘制代码按成片需要整理，**未**复制样片剧情。

## 关于 OpenMontage

当前长文转视频流程**不使用** OpenMontage。本工具包不含其源码，也不再把它列为依赖或借鉴来源。
