# 映屿 · 成员 C 前端

使用 Vue 3、Vite、原生 CSS 和 SVG。建议 Node 22.12+ 或 24。在 frontend 目录执行 npm ci 后，选择以下方式之一。

| 命令 | 用途 |
| --- | --- |
| npm run demo | 在 http://localhost:5173 使用示例数据，先注册一个虚构账号 |
| npm run offline | 生成可双击的 dist-demo.html，免服务演示 |
| npm run dev | 同端口联调，Vite 将 /api/ 代理至 http://localhost:8080 |
| npm run build | 生产文件在 dist，部署时由同源站点提供 /api/ |
| npm test | 用本机 Edge 验证示例流程、移动布局及模拟 HTTP 响应。占用 5193、5194，安装 Chrome 的环境可设置 BROWSER=chrome |

示例和联调请分开运行。示例模式用 sessionStorage 暂存本标签页数据，关闭标签页即丢失。只使用虚构密码。影片编号、年份、匹配度、统计基数均为界面样例，不能作为数据集或算法结论。正式构建不导入 sample.js。封面是根据影片编号绘制的装饰插画。

按仓库《接口文档 v1.1》实现。页面入口 App.vue，网络请求 api.js，装饰封面 Art.vue。登录后用 sessionStorage 保存令牌。推荐页读取当前身份的 10 条结果，详情独立请求。看板不需要登录。

真实三端联调的[验收截图](docs/阶段交接.md)、[演示脚本](docs/演示脚本.md)和[项目总结](docs/项目总结报告.md)已更新。视频单独交付。以下 RECORD 开关仅适用于示例测试。需重新采集示例素材时，在独立工作目录内运行测试并设置环境变量 RECORD=1，浏览器会将截图和录屏帧写至 frontend 上两级的 frames 目录。默认测试不录制。
