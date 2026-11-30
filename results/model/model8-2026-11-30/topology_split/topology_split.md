# Held-out topology test (Chunk 8)

Target dest_total_deficit_W10. MAE in kB on the test topology, [95 % bootstrap CI over test rows].

| train | test | estimator | n train | n test | MAE kB |
|---|---|---|---|---|---|
| leafspine | fattree | mean | 59 | 40 | 7510 [5495, 9899] |
| leafspine | fattree | formula | 59 | 40 | 7701 [5811, 9968] |
| leafspine | fattree | tree | 59 | 40 | 8249 [5788, 11254] |
| leafspine | fattree | gbr | 59 | 40 | 7074 [5139, 9439] |
| (test's own mean) | fattree | oracle mean | 40 | 40 | 7374 [5376, 9818] |
| fattree | leafspine | mean | 40 | 59 | 2243 [1056, 3931] |
| fattree | leafspine | formula | 40 | 59 | 4852 [3591, 6339] |
| fattree | leafspine | tree | 40 | 59 | 7021 [4931, 9352] |
| fattree | leafspine | gbr | 40 | 59 | 4592 [2890, 6629] |
| (test's own mean) | leafspine | oracle mean | 59 | 59 | 2749 [1614, 4368] |
