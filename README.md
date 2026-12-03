# SurveyDelta v0.1

SurveyDelta 在本机对比两版 XLSX 问卷定义，按稳定的 `question_id` 对齐题目，按每道题自己的文本编码对齐选项。HTML 供人复核，JSON 和退出码供脚本使用。工具只生成差异报告，不改写工作簿，也不合并答卷。

## 安装与运行

在 macOS 或 Linux 上使用 Python 3.9 及以上版本。在项目目录执行：

```sh
python3 -m venv .venv
.venv/bin/python -m pip install .
.venv/bin/survey-delta compare examples/example-zh.xlsx examples/acceptance/option-reordered.xlsx --out reports/reorder
```

在浏览器打开 `reports/reorder/report.html`，或读取 `reports/reorder/report.json`。这组输入仅调换 Q7 的显示顺序，退出码为 `0`。安装后也可使用 `python -m survey_delta compare`，参数相同。比较过程离线运行。

## 工作簿格式

复制 [空白模板](examples/template.xlsx) 填写。参考 [中文合成样例](examples/example-zh.xlsx) 和 [英文合成样例](examples/example-en.xlsx)。每个文件只容纳以下两张定义表，第 1 行表头按给定顺序填写：

| 工作表 | A | B | C |
| --- | --- | --- | --- |
| `Questions` | `question_id` | `type` | `wording` |
| `Options` | `question_id` | `code` | `label` |

所有字段都填写为文本。题型使用项目内稳定的文本名称，例如 `single_choice` 或 `text`。没有选项的题只填 Questions。Options 行序即展示顺序。输入编码前，先把 Excel 单元格设为「文本」。数值 `1` 即使格式化为 `00` 也会报错。文本 `01` 与文本 `1` 可以属于同一道题；比较保留大小写、前导零和空格。

题目 ID 全表唯一，编码在同一题内唯一。重复 ID、重复或空编码、找不到题目的选项、非文本值、公式和表头不符都会报错，例如 `duplicate-code.xlsx: Options!B5: duplicate option code '1' for question_id 'Q7'`。全空行可跳过，新增的非空列会报错。工具先检查工作表清单，遇到多余工作表即停止。请只选择题目定义与选项编码文件，勿输入答卷。

## 如何解读结果

| 退出码 | JSON decision | 结论与触发条件 |
| --- | --- | --- |
| 0 | `direct_merge` | 可直接合并。定义一致，或只有新增题目、新增选项、已有选项重排。适用于按文本编码对齐定义的系统。 |
| 1 | `manual_review` | 需人工确认。措辞发生任何文本变化均需核对，工具不判定语义等价。重复标签涉及多组换码时，报告列出候选编码供复核。 |
| 2 | `blocked` | 禁止直接合并。删除题或选项、题型改变、同一编码的标签改变、相同标签明确换码。 |
| 3 | 无有效结果 | 输入校验或文件读写失败。查看标准错误；输出目录若已有报告，它属于此前成功的比较。 |

表中退出码适用于语法正确的 `compare` 命令。整份报告取最严格的结论，并保留每一条变更自己的判定。标签换码也可能产生对应的新增和删除条目；重排仅比较两版共有编码的相对顺序。工具不按题号位置、相似文字或不同语言之间的相似含义匹配。

JSON 包含 `schema_version`、来源文件名 `sources`、整体 `decision` 和 `changes` 列表。每条变更有 `question_id`、`kind`、`decision`、`before`、`after`；选项变更可附带 `code` 或 `label`。HTML 展示相同的新旧值，离线可打开。成功重跑会更新指定目录中的这两份报告。

## 验收

以 `examples/example-zh.xlsx` 为旧版，将下表文件放到同一条命令的新版参数位置。固定输入都在 [examples/acceptance](examples/acceptance) 中。

| 新版文件 | 预期证据 | 退出码 |
| --- | --- | --- |
| `unchanged.xlsx` | 无变更 | 0 |
| `option-reordered.xlsx` | Q7 编码顺序由 1、2、3 变为 3、1、2 | 0 |
| `q7-code-meaning-changed.xlsx` | Q7 编码 1 的标签从「不同意」变为「同意」 | 2 |
| `duplicate-code.xlsx` | 重复编码定位到 Options!B5 | 3 |
| `leading-zero.xlsx` | Q8 的两个文本编码 01、1 分别保留，次序颠倒 | 0 |

```sh
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python scripts/generate_examples.py
```

第一条命令执行读取器、比较规则、输出及真实 CLI 测试。测试也涵盖只改标点时返回 `1`、同标签换码、题型改变、ID 替换和 HTML 转义。第二条命令可重新生成全部合成工作簿。GitHub Actions 的配置在 [.github/workflows/test.yml](.github/workflows/test.yml)。

## 许可

项目原创代码、文档与合成样例采用 [MIT License](LICENSE)。运行依赖的版权信息见 [第三方声明](THIRD_PARTY_NOTICES.md)。
