# bse-data

「北交所研究台」手机端 / 桌面端的第二数据源镜像。

- 客户端会依次尝试：豆包公网源 → 本仓库 jsDelivr 镜像 `https://cdn.jsdelivr.net/gh/linsenko9-netizen/bse-data@main/`
- 四个数据包由 GitHub Actions（`.github/workflows/sync.yml`）每天北京时间 19:10、次日 07:10 从主源抓取后自动提交，无需人工干预
- 文件说明：`data.js`（行情主包）、`data_ext.js`（扩展事件）、`data_notices.js`（公告）、`data_xcheck.js`（交叉校验）

只读镜像，请勿手工改动数据文件。
