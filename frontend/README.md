# Trade Statement Visualizer Frontend

本目录是 MVP 前端。当前阶段实现导入、证券浏览、行情 K 线和交易标记闭环：

- 上传交割单
- 查看证券列表
- 搜索和筛选证券
- 查看不复权日 K 线
- 查看 K 线上的买入 / 卖出聚合标记
- 查看按日期和方向聚合的买卖记录
- 查看逐笔成交明细

## 开发命令

PowerShell 下使用 `npm.cmd`，避免执行策略拦截 `npm.ps1`。

```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

默认通过 Vite proxy 调用本地后端 `http://127.0.0.1:8000`。

## 图表实现说明

当前 K 线图使用原生 SVG 组件实现，避免因 npm registry 网络不可用阻塞 MVP。后续如果需要更强的缩放、tooltip 和大数据量交互，可以再替换为 ECharts 封装。
