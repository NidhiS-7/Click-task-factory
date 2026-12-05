# Validation summary

* repository: `pallets/click` @ `8.5.1`
* base_commit: `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
* tasks built: 5  |  all valid: **True**

| task | f2p | nop reward | oracle reward | mutants killed | static | harbor docker |
|---|---|---|---|---|---|---|
| click-01-bytesize-param-type | 49 | 0.0 | 1.0 | 6/6 | ok | n/a |
| click-02-group-command-aliases | 18 | 0.0 | 1.0 | 5/5 | ok | n/a |
| click-03-option-conflicts-with | 18 | 0.0 | 1.0 | 6/6 | ok | n/a |
| click-04-format-table-helper | 19 | 0.0 | 1.0 | 7/7 | ok | n/a |
| click-05-prompt-max-attempts | 16 | 0.0 | 1.0 | 5/5 | ok | n/a |

## Task diversity
categories: command-dispatch, interactive-input, option-validation, output-formatting, parameter-types

instruction similarity (Jaccard of vocabulary; lower = more different):

* bytesize-param-type x group-command-aliases: 0.147
* bytesize-param-type x option-conflicts-with: 0.124
* bytesize-param-type x format-table-helper: 0.13
* bytesize-param-type x prompt-max-attempts: 0.184
* group-command-aliases x option-conflicts-with: 0.156
* group-command-aliases x format-table-helper: 0.146
* group-command-aliases x prompt-max-attempts: 0.144
* option-conflicts-with x format-table-helper: 0.08
* option-conflicts-with x prompt-max-attempts: 0.13
* format-table-helper x prompt-max-attempts: 0.115
