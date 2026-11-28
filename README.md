# GPU 竞赛提分与协作手册

本手册提供赛场操作速查、五题协作提示词、正确性与性能验证模板，以及同一场次的 Astra 架构评审工具。

1. 先读[正式赛 FAQ](docs/FAQ-正式赛速查.md)，核对头文件、评测位和 Submit 扣次，再填写[赛制与开赛卡](docs/01-赛制与开赛卡.md)。
2. 本地 Astra 使用[总控开场提示词](prompts/05-本地Astra总控开场.md)，给五个本地 Sol 各发一份[派单模板](prompts/06-本地Sol题目派单.md)。开赛后按[八小时协作与远程评审](docs/02-五题协作与Astra续审.md)推进。
3. 用[题目卡](templates/题目卡.md)核对基线、逐档工作量和下一张判别实验。队内用[五题作战板](templates/五题作战板.md)与[评测台账](templates/评测台账.tsv)交接。
4. 保留原有[开赛速用](prompts/01-开赛与快速提问.md)、[架构盲审](prompts/02-Astra-独立架构评审.md)、[续审](prompts/03-Astra-续审与二意见.md)、[送评交接](prompts/04-队友交接与送评.md)、[通用 Skill](skills/contest-score-collaboration/SKILL.md)、[独立评审 Skill](skills/astra-independent-review/SKILL.md)和[原版通用提示词](originals/pro/竞赛通用提示词%281%29.md)。

脚本从本机环境读取个人获准的 API 凭据。示例数据是合成算例。
