# Trade Statement Visualizer Frontend

本目录是 MVP 前端。当前阶段实现无行情版本的交易浏览闭环：

- 上传交割单
- 查看证券列表
- 搜索和筛选证券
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
