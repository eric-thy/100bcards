# 100bcards.com 存档导出与可导入 JSON 转换方案

## 1. 目标与适用范围

本方案用于将浏览器中已有的 `100bcards.com` 游戏进度导出，并转换成 100bcards 项目“存档数据”功能可以导入的 JSON 文件。

项目地址：[eric-thy/100bcards](https://github.com/eric-thy/100bcards)。

整体流程为：

```text
本地 HTTPS 服务器
    → 通过 DNS 或 hosts 将目标域名指向本地服务器
    → 以原域名打开只读导出网页
    → 读取该源的 localStorage 等浏览器存储
    → 生成同源存储报告 JSON
    → 提取 human-archive-pixel-2 并进行第二次 JSON 解析
    → 包装为项目官方存档格式
    → 校验并通过项目页面导入
```

本方案只适用于自己拥有或已获授权的浏览器、域名解析环境及服务器。导出阶段不修改原站存储；最后的“导入”操作则会按照用户指令写入目标浏览器的存档。

## 2. 核心原理：必须保持同源

浏览器存储按照“源（origin）”隔离。源由以下三部分共同决定：

```text
协议（scheme）＋主机名（hostname）＋端口（port）
```

原存档位于：

```text
https://100bcards.com
```

因此，导出网页也必须以完全相同的源打开。以下做法通常无法读取原存档：

- 直接使用本地服务器的主机名或地址打开网页；
- 使用其他域名、子域名或非默认端口；
- 将 HTTPS 改为 HTTP；
- 使用不含原存档的其他浏览器配置文件或隔离会话。

其原因是这些页面与原页面不属于同一个源，即使网页代码完全相同，也只能看到另一份空的存储空间。

100bcards 的游戏进度主要保存在 localStorage 键：

```text
human-archive-pixel-2
```

因此，对本游戏而言，成功读取该键即可获得存档主体；Cookie、IndexedDB、Cache Storage 等可以作为通用报告的附加内容，但不是本游戏转换所必需的数据。

## 3. 第一步：建立本地 HTTPS 服务器

### 3.1 服务器职责

本地服务器至少提供两项能力：

1. 在 HTTPS 默认端口提供只读导出网页；
2. 接收或提供导出报告文件。

报告较小时，可以由网页直接生成并下载 JSON。若浏览器对 Blob 下载兼容不佳，或报告较大，可以采用已验证的替代方式：

1. 网页通过同源 `POST` 请求将 JSON 报告上传到本地服务器；
2. 服务器以流式方式写入文件，避免一次性占用过多内存；
3. 上传完成后返回普通 HTTPS 下载地址；
4. 浏览器通过普通文件下载取得报告，不再依赖 Blob 下载。

上传接口应设置请求体大小上限、使用随机且严格的文件名，并避免目录浏览和路径穿越。该接口若没有独立身份认证，不应暴露到不受信任的网络或公网。

### 3.2 证书要求

浏览器要求 `https://100bcards.com` 的证书有效，因此本地服务器需要：

- 一张 subjectAltName（SAN）包含 `100bcards.com` 的服务器证书；
- 一条浏览器愿意信任的证书链。

在不持有原网站私钥的情况下，通用做法是创建仅供本次测试使用的本地 CA，再由它签发目标域名的服务器证书，并在浏览器所在环境中临时信任该 CA。

CA 私钥属于敏感材料，应妥善保管，不分发、不提交版本库。完成后应取消不再需要的信任并清理测试证书。

如果浏览器支持忽略SSL验证错误，也可直接忽略SSL错误，不需要本地CA

## 4. 第二步：通过 DNS 或 hosts 导向本地服务器

二选一即可：

### 方案 A：本地 DNS

让目标域名的解析结果指向本地 HTTPS 服务器，其他域名仍转发给正常上游 DNS。DNS 服务应同时考虑常见查询类型，避免浏览器通过其他地址族绕过本地服务器。

优点是无需逐个修改浏览器所在系统的 hosts；缺点是需要额外运行 DNS 服务，并处理缓存、备用解析和转发问题。

### 方案 B：hosts

在浏览器所在环境中，将目标域名直接映射到本地 HTTPS 服务器。此方式更直接，但某些代理解析方式可能不经过系统 hosts，需要以实际请求是否到达本地服务器为准。

### 验证重点

无论采用哪种方式，都应先确认：

- 浏览器访问的是 `https://100bcards.com`，地址栏没有被替换为本地主机名；
- 请求实际到达本地 HTTPS 服务器；
- 证书被浏览器接受；
- 打开的是本地导出网页，而不是原网站页面。

完成导出后，应恢复 DNS 或 hosts 修改，避免影响原网站的正常访问。

## 5. 第三步：打开网页并只读导出存档

### 5.1 只读约束

导出网页只能调用读取接口，不应执行以下操作：

- 不调用 `localStorage.setItem()`、`removeItem()` 或 `clear()`；
- 不调用 sessionStorage 的写入或清理接口；
- IndexedDB 只使用 `readonly` 事务；
- 不创建、改写或删除 Cache Storage 内容；
- 不注册新的 Service Worker；
- 不清除站点数据来“解决”证书、缓存或页面异常。

读取 localStorage 的最小逻辑如下：

```javascript
const entries = {};
for (let i = 0; i < localStorage.length; i++) {
  const key = localStorage.key(i);
  entries[key] = localStorage.getItem(key);
}
```

通用报告还可以包含 `document.cookie`、sessionStorage、IndexedDB 和 Cache Storage 的只读枚举结果，但应注意：

- HttpOnly Cookie 不会暴露给网页 JavaScript；
- sessionStorage 通常只代表当前标签页的当前会话；
- 某些 IndexedDB 对象不能直接被 JSON 序列化；
- 浏览器历史、密码、HTTP 缓存及其他源的数据不属于该网页可读取的范围。

### 5.2 报告结构

已验证的报告采用以下顶层结构：

```json
{
  "format": "lan-origin-storage-export/v1",
  "exportedAt": "<导出时间>",
  "origin": "https://100bcards.com",
  "errors": [],
  "data": {
    "localStorage": {
      "count": 1,
      "entries": {
        "human-archive-pixel-2": "<包含游戏存档的 JSON 字符串>"
      }
    }
  }
}
```

这里有一个容易忽略的特点：`human-archive-pixel-2` 的值不是直接嵌入的对象，而是一个**经过 JSON 字符串编码的值**。因此，读取报告后需要两次解析：

1. 第一次解析整个导出报告；
2. 取出 `human-archive-pixel-2` 的字符串值，再解析一次，得到真正的游戏存档对象。

另一个可能出现、但不属于游戏存档主体的键是作者说明的已读标记。转换时只提取 `human-archive-pixel-2`，不要把其他 localStorage 项混入存档。

## 6. 第四步：解析并生成可导入 JSON

### 6.1 官方包装格式

已验证的项目导入器同时接受两类输入：

1. 游戏存档对象本身；
2. `kind` 为 `save`、且含有 `data` 对象的官方导出包装。

为了与项目自身“下载文件”功能保持一致，推荐使用第二种格式：

```json
{
  "app": "1in100billion",
  "kind": "save",
  "v": 1,
  "exported": "<原报告的导出时间>",
  "lang": "zh",
  "data": {
    "keys": [],
    "level": {},
    "packs": {}
  }
}
```

其中 `data` 必须是第二次解析得到的完整对象，而不是字符串，也不能只保留示例中的三个字段。

### 6.2 Python 转换示例

```python
import json
from pathlib import Path

source = Path("同源存储报告.json")
target = Path("100bcards-可导入存档.json")

report = json.loads(source.read_text(encoding="utf-8"))

assert report["format"] == "lan-origin-storage-export/v1"
assert report["origin"] == "https://100bcards.com"
assert not report.get("errors"), report.get("errors")

entries = report["data"]["localStorage"]["entries"]
raw_save = entries["human-archive-pixel-2"]

# localStorage 中的值本身仍是一段 JSON，需要第二次解析。
data = json.loads(raw_save)

assert isinstance(data, dict)
assert isinstance(data.get("keys"), list) or data.get("level") or data.get("packs")

payload = {
    "app": "1in100billion",
    "kind": "save",
    "v": 1,
    "exported": report["exportedAt"],
    "lang": "zh",
    "data": data,
}

target.write_text(
    json.dumps(payload, ensure_ascii=False, indent=2),
    encoding="utf-8",
)

# 回读并验证：转换后的 data 必须与原始存档对象完全等价。
check = json.loads(target.read_text(encoding="utf-8"))
assert check["data"] == data

print(f"已生成：{target}")
```

### 6.3 不应采用的转换方式

以下文件通常不是正确的导入文件：

- 直接把整份 `lan-origin-storage-export/v1` 报告交给游戏导入；
- 只复制 localStorage 的所有键值，而不提取游戏存档键；
- 将 `human-archive-pixel-2` 的字符串直接作为 `data`，没有进行第二次解析；
- 对字符串再次 `JSON.stringify()`，导致 `data` 变成带转义符的字符串；
- 自行重建存档并遗漏等级、卡包、许愿历史、保底或其他扩展字段。

最稳妥的方法是“完整提取并包装”，不要根据当前已知字段手工删选。

## 7. 第五步：校验转换结果

建议进行三层校验。

### 7.1 结构校验

确认输出文件满足：

- 顶层为 JSON 对象；
- `app` 为 `1in100billion`；
- `kind` 为 `save`；
- `v` 为 `1`；
- `data` 为对象而非数组或字符串；
- `data` 至少包含卡片、等级或卡包信息，能通过项目导入器的基本检查。

### 7.2 数据完整性校验

将输出文件的 `data` 与第二次解析得到的原对象进行递归相等比较，并额外记录：

- `keys` 数量及去重后的数量；
- `draws`；
- `level.lv` 与 `level.charge`；
- `wishHistory` 数量；
- `cardWishes` 数量；
- `packs` 中各卡包的数量；
- `pending` 和 `parked` 是否存在未完成的抽卡状态。

只比较文件大小或少数字段不足以证明完整转换；递归相等比较更可靠。

### 7.3 实际导入校验

在隔离的浏览器测试环境中使用项目真实导入功能：

1. 打开“存档数据”；
2. 选择生成的 JSON 文件，或粘贴其完整文本；
3. 点击“导入这份数据”；
4. 等待页面自动刷新；
5. 检查页面识别的卡片数、等级和开包数，并检查控制台是否出现相关错误。

测试环境应与保留真实存档的浏览器环境隔离，避免验证过程覆盖真实进度。

项目网页刷新后可能按照当前版本规则规范化数据或结算尚未完成的状态，因此应区分两件事：

- **转换正确性**：输出文件中的 `data` 是否与原存档完全等价；
- **载入后状态**：游戏自身刷新后是否对某些字段进行了结算或调整。

若页面显示值发生变化，应先比较源文件与转换文件，不要直接认定是转换丢失或修改了数据。

## 8. 正式导入

确认备份目标浏览器的现有存档后：

1. 打开 100bcards；
2. 进入“存档数据”；
3. 点击“选择文件”，选择转换后的 JSON；
4. 也可以粘贴文件全文并点击“导入这份数据”；
5. 等待导入成功提示和自动刷新。

导入会覆盖目标浏览器中现有的 100bcards 存档，不能把两份存档自动合并。

## 9. 常见问题定位

### 页面打开了，但读取不到存档

优先检查是否真正同源，以及是否使用了原来保存进度的浏览器配置文件。直接通过本地地址打开页面是常见错误。

### 打开了原网站而不是本地网页

说明 DNS、hosts、缓存或代理解析仍使请求流向原站。应以本地服务器是否收到请求为判断依据。

### 浏览器提示证书错误

检查服务器证书的 SAN 是否包含目标域名，以及本地 CA 是否被当前浏览器信任。不要通过关闭全系统证书校验来长期绕过问题。

### 报告解析成功，但游戏提示没有有效存档

重点检查是否进行了第二次 JSON 解析，以及 `data` 是否为完整对象。不要把整个存储报告当作游戏存档。

### 数据较大或浏览器无法下载 Blob

改用同源上传至本地服务器，再通过普通 HTTPS 文件地址下载。上传和下载后均可使用 SHA-256 核对字节一致性。

## 10. 完成后的清理与安全建议

- 恢复临时 DNS 或 hosts 修改；
- 停止本地 DNS 和 HTTPS 服务；
- 取消不再需要的本地 CA 信任；
- 妥善删除不再需要的存档副本和服务器导出文件；
- 不公开分享存档报告、可导入文件或 CA 私钥；
- 不上传来源不明的存档，也不在不受信任的设备上导入；
- 项目更新后，应重新核对其当前导入函数和包装字段，不应假定格式永远不变。

## 11. 最小复现检查清单

- [ ] 本地 HTTPS 页面能够以 `https://100bcards.com` 打开；
- [ ] 使用原来保存进度的浏览器配置文件；
- [ ] 导出阶段没有任何站点存储写入；
- [ ] 报告中存在 `human-archive-pixel-2`；
- [ ] 对该键的值进行了第二次 JSON 解析；
- [ ] 输出采用官方 `kind: save`、`v: 1` 包装；
- [ ] `data` 是完整对象，且与原存档递归相等；
- [ ] 已在隔离环境中通过项目真实导入功能验证；
- [ ] 正式导入前已备份目标浏览器的现有存档；
- [ ] 完成后已恢复解析配置并清理敏感文件。
