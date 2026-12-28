# V4 with one part removed (same saved Patram answers, test split)

Made from the saved reads of `final_v4b` by deciding V4 again with one part switched off
(no new Patram call). Fewer silent errors is better; more accepted is better.

| V4 variant | Accepted | Right when accepted | Silent errors | Where the change shows |
|---|---|---|---|---|
| V4 full | 64.24% | 99.838% | 41 | - |
| without the blur rule (D-099) | 67.22% | 99.645% | 94 | stress 17 -> 67 |
| without split-letter probabilities (D-099) | 63.43% | 99.780% | 55 | regional 3 -> 17 |
| without read repairs (D-088..D-096) | 60.08% | 99.772% | 54 | CORD 0 -> 8, InvoiceBenchmark 2 -> 4 |
| without text points 15 (back to 10, D-087) | 43.99% | 99.891% | 19 | SROIE 15 -> 3, but 20 points less accepted |
| without the two-read confidence rule (D-094) | 56.67% | 99.834% | 37 | 7.6 points less accepted |

Text points 15 and the two-read rule were chosen on the tune split; they trade a few more
silent errors for much more accepted. The other parts remove errors and were found on test
bills (disclosed). Two more V4 settings (whole-page totals, keeping Indian vowel signs)
change nothing on these saved reads: the first only changes which zoom calls a live run makes,
the second only how text is compared.
