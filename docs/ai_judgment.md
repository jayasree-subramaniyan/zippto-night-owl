# AI Judgment
I used Claude to plan the work, set reference numbers and review the results, and Antigravity to write the code, dashboard and documents.
AI helped most with speed: cleaning SQL, experiment statistics, tests and charts.
Checks used: expected values written as automated tests, a separate pandas recomputation of night margin, browser testing of the dashboard, and a review of the output by a second model.
Where AI was wrong:
1. The report labelled 0.826 as the sample ratio mismatch p-value. It was the pre-launch balance p-value; the correct SRM p-value is 0.339. Tests passed, so only reading the report against the outputs caught it.
2. Claude first recommended keeping Bengaluru and Mumbai together. Splitting them showed Mumbai only breaks even and lost money in weeks 5-8, so it is now on probation.
What I learned: passing tests do not prove that the text or the decision is right.
