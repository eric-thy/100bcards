# 1 in 100 Billion · 1000亿分之一

从地球历史上的所有人类中抽一张卡，看看这一次你会是谁。

## 两个版本

| 版本 | 在线地址 | 说明 |
| --- | --- | --- |
| 新版 | <https://eric-thy.github.io/100bcards/> | 市场把所有卡包摆在一起，随时领取、不限次数；礼物不限量 |
| 原版 | <https://eric-thy.github.io/100bcards/original/> | 市场按时间轮换货架，礼物每日有上限 |

## 功能

- 开包抽卡，卡面是像素头像 + 五维雷达图
- 图鉴按稀有度归档，可以收藏
- 市场、奖杯、等级、礼物、分享卡片
- 离线存档迁移：支持复制/粘贴压缩存档码、导出/导入 JSON 文件与导入前自动备份撤回
- 17 种界面语言

## 运行

没有构建步骤，没有依赖，也没有任何网络请求。

- 在线：<https://eric-thy.github.io/100bcards/>
- 本地：直接用浏览器打开 `index.html`（原版打开 `original/index.html`）

进度、图鉴和语言选择保存在浏览器的 localStorage（键 `human-archive-pixel-2`）。清理浏览器数据会重置进度。

## 实现

单个 `index.html` 里装着全部 HTML / CSS / JavaScript：字体以 base64 内嵌，卡面与卡包用 Canvas 与 WebGL 实时绘制，人物数据直接打包在脚本里。人物资料、稀有度与文案全部本地生成。

## 说明

- `privacy.html`、`contact.html`、`terms.html`、`site.css` 是配套的静态页面。
- 内容与卡面来自 [100bcards.com](https://100bcards.com/)（Shenhu Xiaode）。
