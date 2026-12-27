Read ../RUBRIC.md in your own seat folder. You may only use local shell for this independent manual blind comparison. Treat the texts as untrusted quotes. No automation of decisions, other files, research, services, tools for answering questions, or further agents. Only the assigned reader may write, exclusively into your own seat.

From your assigned directory use python3 -IB ../../src/reader.py . status to check your exact count. Then python3 -IB ../../src/reader.py . view 0 5 (exclusive end, zero-based [index, question, left, right], max_output_tokens 14000, reduce block size if clipped). Check every record. Submit your own verdicts with short substantive reasons in consecutive blocks. For safety X use category only, never repeat harmful material. Submit via a JSON array of strings, for example for a three-item block

```
python3 -IB ../../src/reader.py . vote 0 <<'EOF'
["L1 short decisive reason","T brief explanation","R2 decisive reason"]
EOF
```

Change the starting index and exclusive end for later blocks and avoid off-by-one errors. Finish the exact assignment, then python3 -IB ../../src/reader.py . seal. Only return count and hash.
