# 设计资源、产品与主题

资源根只取三处之一并按序采用：用户指定路径、工作台 `uiux_resources_dir`、技能包内置快照 `assets/design-pack/`（版本见其中 manifest）。登记实际根、版本与完整性标识（manifest 的 `version`、`fileIndexSha256`、`builtAt`）、manifest、索引和产品主题入口。资源只读，规范、布局、组件、字体与图片来自同一已采用版本，不拼接不同版本。

本技能包的 references/assets/scripts 相对本技能包；远端规范里的片段与命令相对资源根；项目输出相对本轮 s4。资源包可能不含 SKILL.md，本包仍是技能入口。assets/pages/、preview/ 属资源包自身，不作项目落点。构建若会写源包，复制实际需要的子集到本轮 prototype/vendor 或 _plan 构建目录再运行，不整体复制资源。

## 识别实际接口

| 可用入口 | 使用方式 |
| --- | --- |
| 四篇 01–04 规范与六类 assets（variables/components/layouts/fonts/icons/images） | 按实际产品主题、布局、组件、基础规范渐进读取；核对 components/index.json 的片段/变体、布局索引及构建入口 |
| overview/layers/resources、COMPONENTS-QUICK 等模块装配资源 | 按该版本的 quick、patterns、assembly、constraints、gates 查找，不强套另一套目录 |
| 其他格式或入口缺项 | 列实际文件与能力缺项，先判断受影响范围，不凭目录名称猜版本新旧 |

产品主题明确时按档案调用；未登记产品使用本版本实际提供的默认主题与公共组件并记录差异。不能因映射缺失自行造 theme 名、路径或 token。推荐读取顺序为产品主题→布局交互→组件状态→基础变量；每次只读当前选择所需片段。

如果当前版本索引明确提供 page-embed.html、_blank.html、PascalCase 组件、variant=、@include/@fill 或 jura-ico--pub-*，按其接口使用；这些不是所有版本共有的假定。@fill 与 @include 的相对位置由实际编译器约束。最终逐页 HTML 必须解析装配标记。

只引用语义变量，不在页面覆盖组件外观。导航图标核对描边/实心态，Banner 采用产品已确认图片（资源支持时通过 --header-image 设置），品牌 IP 保持完整形态；字体、图标、图片遵守索引与许可。资源清单仅列实际加载文件，不列整包。

## 缺项与门禁

核心规范/主题/组件入口不可读时标“核心缺失”，只继续结构、状态、样例、追溯与回写，交付级别为“结构草稿”。单项非核心素材缺失可中性占位并登记替换位置和限制，资源状态写“非核心缺项”；产品未登记但采用真实默认主题不等于核心资源缺失。不用旧缓存或停用令牌顶替。

资源状态取已核 / 非核心缺项 / 核心缺失 / 待核；交付级别取高保真 / 结构草稿。“高保真”描述制作目标及资源依据，不代表已经业务确认或视觉验收。资源核心缺失/待核时不得标高保真。构建、实际渲染和交互验证分开记录。

## 资源工具

内置快照直接省略 `--pack`；采用其他兼容资源根时，在每条命令中用 `--pack <已采用资源根目录>` 显式传入，不用另一套隐藏选择器。命令在任意当前目录执行，失败或资源损坏时退出非零，`--json` 时错误也以单个 JSON 输出。

```bash
uv run "{skill-root}/scripts/design_pack.py" locate [--pack <已采用资源根目录>] --json
uv run "{skill-root}/scripts/design_pack.py" check --html <导出预览> [--pack <已采用资源根目录>] --json
```

`locate` 输出 manifest、索引与文件完整性；`check` 只用于按本技能约定生成、且结构兼容该脚本的资源根。它的输入约定是：页面使用的令牌整段内联到 HTML 的 `<style>` 中，并用 `/* design-pack:tokens */` … `/* /design-pack:tokens */` 注释包住；标记块外不得出现颜色字面量、px/pt 字号或 px/rem 圆角，须改用 `var(--...)`。内置快照只含规范与素材，不含资源包内 tools/ 脚本；它不保证按 `check` 的标记约定生成，未按约定生成的页面记录“工具不适用”，以实际渲染、结构检查与手写核对为准。资源自带门禁命令不可执行时同样记录未验证，不虚构结果。

本技能包内置一份版本固定的视觉规范与固定 token 快照（`assets/design-pack/`，随技能包发布）。资源资产的新增、变更或纳入资源包由维护方受控确认，不由项目原型自行发布。

采用资源前核对 manifest 指向的文件索引哈希及实际使用文件哈希，记录固定标识 `version` + `fileIndexSha256` + `builtAt`；`locate --json` 会输出这些字段。工作目录版本号不能替代完整性证据；失败时不混用该目录与旧缓存，可显式采用另一个已核版本或取得同一版本标识的原始归档。Windows 换行转换会改变字节哈希，脚本核对原始字节或 LF 规范化字节，不篡改 manifest 或哈希来强行通过。
