# Chat Route

在 Windows 版 Codex 桌面端输入草稿时，Chat Route 会判断是否值得切换对话或执行模式。保持当前状态时不弹窗。出现建议后可按 **Tab** 采纳，最后由你决定是否发送。

这是一个非官方 Windows 托盘程序，主要面向中文界面和中文提示词。它依赖 Windows UI Automation、客户端快捷键和本地会话格式，客户端升级后可能需要适配。

| 输入示例 | 可能出现的建议 |
| --- | --- |
| 顺便问一下，为什么寄生电容会影响放大器的增益？ | 侧边对话 |
| 保留这一版，另做一套方案，先比较几种技术路线。 | 分支 + 计划模式 |
| 方案已定，持续验证到连续十轮通过为止。 | 当前对话 + 持续模式 |
| 在调试软件时询问阳台种植 | 新对话 |

## 快速开始

**[下载 Windows x64 安装包（v3.0.0）](https://github.com/XZ335-CMD/chat-route/releases/download/v3.0.0/ChatRoute-3.0.0-windows-x64-setup.exe)** · [校验文件](https://github.com/XZ335-CMD/chat-route/releases/download/v3.0.0/SHA256SUMS.txt)

安装包内置独立的 Python 3.11.9，适用于 Windows 10/11 x64（需 .NET Framework 4.8）。先在托盘退出旧版，再双击安装。安装完成后选择 Launch Chat Route，或在开始菜单搜索 Chat Route。程序默认不随系统启动。可从 Windows 已安装的应用中卸载。

安装包未进行代码签名。请核对下载来源和 SHA-256。若本机已配置 OpenAI 密钥，停笔后就可能发出计费请求。需要离线运行时请先在托盘选择「仅使用本地规则」。卸载会保留已保存的密钥，可在卸载前通过托盘设置清除。

## 从源码运行

使用 Windows x64、.NET Framework 4.8 和按当前用户默认路径安装的 Python 3.11。无需安装第三方 Python 包。用 PowerShell 执行以下命令。

~~~powershell
git clone https://github.com/XZ335-CMD/chat-route.git
Set-Location chat-route
.\preview\build.ps1
Rename-Item -LiteralPath .\preview\ChatRoute.next.exe -NewName ChatRoute.exe
Start-Process -FilePath .\preview\ChatRoute.exe
~~~

保留整个目录。打开 Codex 对话，输入示例并停顿几秒。可通过托盘图标查看状态、暂停或退出。程序不会自动开机启动。无需安装提交钩子。

> **隐私提醒**　启用 GPT 后，停笔就可能将未发送的草稿及选取的用户历史发送到 OpenAI API 并产生费用。程序会尝试读取已有的 OPENAI_API_KEY 环境变量或本机保存的密钥。如需离线使用，在输入内容前从托盘选择「仅使用本地规则」。本地规则不具备 GPT 的语义理解能力。
## 启用 GPT

右击通知区域里的 Chat Route 图标，选择「设置 OpenAI API Key…」。在本机填写 [API Key](https://platform.openai.com/api-keys) 并点「测试并保存」。内置合成示例通过后，密钥用当前 Windows 账户的 DPAPI 保护后存放在 %LOCALAPPDATA%\ChatRoute\openai.dpapi。也支持 OPENAI_API_KEY 环境变量，已保存的本地配置优先。清除本地密钥不会删除系统环境变量。不要在对话里发密钥。调用 OpenAI API 会产生独立费用。

使用 [gpt-6-luna](https://developers.openai.com/api/docs/models/gpt-6-luna) 与 Responses API 的结构化输出，store=false。未发送的草稿稳定约 1.2 秒后就可能发往 API，即使最终没有按发送键。编辑中多次停顿可能多次计费。主面板用唯一的对话标题和末尾用户消息与本地索引匹配，只读当前分支和分叉前继承的用户文字。无法确认、检测到回滚或处于侧边对话时，仅用该面板已加载的用户文字。托盘显示「历史」或「面板」及条数。

路由请求包含草稿（最多 1200 字符）、模式标记、最近最多 4 条用户摘录（每条最多 240 字符）及可用的主线摘要。较早历史首次使用或发生变化时，另发一次摘要请求，最多选 24 条旧用户摘录，每条最多 160 字符。该请求不含草稿或最近四条。程序仅在内存中复用同一线程、同一段早期历史的摘要。不会把助手回复、附件、工具输出、标题或线程 ID 作为历史发给 API。截断和脱敏仅是尽力而为。

处理不宜外发的内容前，先在托盘选「仅使用本地规则」或「暂停提醒」。也可以从草稿首字开始使用【本地】或【继续】前缀，本次不请求 API 也不弹窗，前缀仍会随输入发送。暂停期间输入过的内容可能成为后续上文，私密材料请保持隔离。无密钥、超时、权限、限流等情况回退到本地规则；托盘显示最近的状态，常规请求限时 4 秒，含摘要时合计限时 8 秒。连续失败后短暂退避。程序不记录请求正文。密钥可能被同一 Windows 账户运行的程序使用，请保护本机环境。

## 按 Tab 采纳

只有出现带 Tab 标签的建议且仍聚焦原草稿时，按一次 Tab 才会尝试采纳。直接按 Enter 仍由客户端发送。只在浮窗可见时临时向 Windows 注册无修饰键 Tab，隐藏时释放。在切换焦点的瞬间可能抢先于客户端处理 Tab。显示建议时可能覆盖客户端本身的 Tab 补全。

- 侧边及新对话调用桌面快捷键 Ctrl+Alt+S、Ctrl+N。分支使用当前聊天标题菜单的「分叉」，不会替你选择工作树或创建 Git 提交。
- 目标输入框为空时才复制纯文本，原输入框保留原稿。不会自动发送。附件、提及、富文本及当前选区不能保证转移，请发送前核对。已有草稿、弹窗等待确认或无法定位目标时可能只完成导航。
- 在此版本的 Codex 上，计划采用原生「计划」技能，持续采用「目标」入口。返回普通模式尝试关闭持续开关或可识别的计划按钮。遇到计划技能标签缺少移除按钮时，请在输入框手动移除。持续模式需要客户端与模型支持，退出时可能恢复为不同的推理强度。
- 组合建议先切换对话，再尝试调整模式。界面更新、焦点变化、多个并排面板或自定义快捷键可能导致部分操作失败。托盘可能给出提示。模型仅决定白名单分类，不提供键盘指令。

## 开发与检查

如需生成安装包，请在干净的仓库根目录运行 `./installer/build.ps1 -Compiler '你的 ISCC.exe 完整路径'`。已用 Inno Setup 6.7.3 验证。构建脚本从 Python 官网获取嵌入版并校验 SHA-256，产物在 `dist/`。Python 许可证随运行时分发。

主程序 preview/ChatRoute.cs，API 设置与面板读取 preview/Routing.cs，采纳动作 preview/Accept.cs，分类桥接 preview/bridge.py，模型与输入筛选 preview/gpt_route.py。依赖原本地规则及用户目录 Python 3.11。构建请在项目根目录执行 preview/build.ps1，产物为 preview/ChatRoute.next.exe。退出已运行的旧版并备份后再更换。

离线验证用 python -I -B -S 分别运行 preview/test_preview.py、preview/test_bridge.py、preview/test_history.py、preview/test_gpt_route.py。模型测试使用模拟返回，不代表实测语义能力。运行 ChatRoute.exe --context-check 的退出码 10 至 14 分别表示当前焦点面板捕获用户气泡 0 至 4 条，8 表示输入框未聚焦，9 表示不在目标程序。


