# 卫戍协议 · 随机转盘（在线多人版）

一个「房间 + 实时同步」的抽签网页：**只有队长页面能摇**，队员 / 大屏页面只读、实时看到所有人的结果。每个队长抽自己的一套（主盟约 + 小盟约 + 3 个策略），抽完自动同步到房间结果和大屏。

- 前端：单文件 `index.html`（图标/头像已内嵌 base64，离线可用）
- 服务端：`server.py`（Python 纯标准库，无第三方依赖），SSE 实时推送
- 数据：**只在服务器内存中**（不写磁盘、不存你的电脑）；浏览器端用 localStorage 缓存
- 房间码：多个房间互不干扰；房间码可以中文/英文/数字

---

## 一、本地先试（可选）

需要 Python 3.9+（一般电脑没有可跳过，直接用 Render 上线）。

```powershell
cd 本文件夹
python server.py
```

- 队长（能摇）：http://localhost:3000/?room=测试
- 队员 / 大屏（只读）：http://localhost:3000/?room=测试&screen=1

同一个房间码共用一块大屏。

---

## 二、用 GitHub + Render 上线（你有 GitHub 账号就够了）

> Render 可以直接用 GitHub 登录，不需要单独注册邮箱；按下面的步骤点几下就好。
> **不要把密码发给我或任何人**；你自己在浏览器里授权即可。

### 1. 把文件传上 GitHub
1. 打开 GitHub → 右上角 `+` → **New repository**，名字例如 `weishe-wheel`，Public / Private 都行 → Create。
2. 进仓库 → **Add file → Upload files** → 把本文件夹里的这 4 个文件拖进去：
   - `server.py`
   - `index.html`
   - `requirements.txt`
   - `README.md`
3. 下方 Commit changes → **Commit changes**。

### 2. Render 上创建服务
1. 打开 https://render.com → 右上角 **Sign in** → **Sign in with GitHub**，在 GitHub 页点上授权（你自己操作，不用把密码给任何人）。
2. 进入 Dashboard → **New +** → **Web Service**。
3. **Connect a repository**：选择刚才的 `weishe-wheel`（如果列表里没有，点 *Configure account*，在 GitHub 授权页里勾选该仓库 → Install → 返回）。
4. 按下表填：

   | 项目 | 填什么 |
   |---|---|
   | Name | `weishe-wheel`（随便） |
   | Region | 选离你近的（有 Singapore 就选它） |
   | Runtime | **Python 3** |
   | Build Command | `pip install -r requirements.txt` |
   | Start Command | `python server.py` |
   | Instance Type | **Free** |

5. 点 **Create Web Service**，等 1–2 分钟 → 页面顶部出现网址：`https://xxxx.onrender.com`。

### 3. 活动当天怎么用
- **队长**（可摇）：
  `https://xxxx.onrender.com/?room=房间码`
  → 输入自己的名字 → 开始摇。每位队长抽自己的一套。
- **队员 / 大屏**（只读，看到所有人的结果）：
  `https://xxxx.onrender.com/?room=房间码&screen=1`
  （队长页面上也有「打开大屏 ↗」和「复制邀请链接」按钮）
- 战队多的话，用不同房间码（如 `A队`、`B队`、`决赛`）就是互不干扰的多个房间。
- 建议大屏用 **F11 全屏**，字体自动放大。

### 4. Render 免费版注意事项
- **会休眠**：大约 15 分钟没人访问就睡着；下一个人打开可能要等 20–60 秒唤醒（正常）。活动期间只要还有页面开着（页面每 40 秒会自动 ping 一次），就不会睡。
- **记录**：数据只在服务器内存里，不写磁盘；同时每位队长的浏览器里会缓存「自己那套结果」，队员/大屏浏览器也会缓存上次看到的结果。
  - 如果服务器睡着/重启：队长重新打开自己的页面，会自动把浏览器里缓存的那套结果重新上报（记录恢复）。
  - 活动进行中**不要重新部署、不要点重启**服务；结束后可以先导出/记录大屏内容，再随便。
- 免费实例配置很小，100 人以内同时看大屏完全没问题。

---

## 三、说明

- 权限：只有打开「我是队长（开始抽）」并输入名字的页面能摇；点「我是队员 / 打开大屏」或直接打开 `&screen=1` 的页面是只读的。
- 每队长的抽签池（策略/主/小）各自独立，各自「重置」只影响自己；「重置」会把自己在房间大屏上的结果撤下。
- 「重置前不重复」「主盟约勾选过滤」「小盟约避开与主盟约契合」等规则与单机版一致。
- 防卡死：SSE 自动重连；服务端广播队列有长度上限；每房间最多保留 200 条结果；前端用 CSS 动画，不阻塞页面。
- 素材来源：PRTS「卫戍协议」盟约图标 & 策略发起人图标。
