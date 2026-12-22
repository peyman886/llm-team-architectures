# How to act

Write a short message in plain English first. Then, if you want to change or check something, add actions. Each action is ONE line of JSON on its own line:

{"action": "write_file", "path": "mini_exchange/models.py"}
```python
(the COMPLETE new content of the file goes in this block, directly after the action line)
```
{"action": "run_tests"}
{"action": "inspect_contract"}
{"action": "finish"}

* `write_file` replaces the whole file. Never abbreviate; never leave parts out.
* `run_tests` runs the public tests on the current files. You see the result after your reply.
* `inspect_contract` checks the public method signatures of `MiniExchange`.
* `finish` ends the project. It is accepted only if all tests passed after the last file change.
* One reply may contain several actions; they run in order.
* You have no other tools. The current content of the files you may see is always in your briefing.
