| | case | canvas | buffer | pixel ratio | camera | phase | why |
|---|---|---|---|---|---|---|---|
| **FAIL** | loading-turn-gate | 956x376 | 880x1592 | 2 | 0.553 | title | stretched: buffer 880x1592 (0.553) on a canvas of 956x376 (2.543)<br>camera aspect 0.553, canvas 2.543<br>buffer 880x1592 is smaller than 1912x752 (pixel ratio 2) |
| **FAIL** | loading-turn-title | 956x376 | 880x1592 | 2 | 0.553 | title | stretched: buffer 880x1592 (0.553) on a canvas of 956x376 (2.543)<br>camera aspect 0.553, canvas 2.543<br>buffer 880x1592 is smaller than 1912x752 (pixel ratio 2) |
| **FAIL** | loading-turn-drive | 956x376 | 880x1592 | 2 | 0.553 | driving | stretched: buffer 880x1592 (0.553) on a canvas of 956x376 (2.543)<br>camera aspect 0.553, canvas 2.543<br>buffer 880x1592 is smaller than 1912x752 (pixel ratio 2) |
| pass | landscape-gate | 956x376 | 1912x752 | 2 | 2.543 | title |  |
| pass | landscape-title | 956x376 | 1912x752 | 2 | 2.543 | title |  |
| pass | landscape-board | 956x376 | 1912x752 | 2 | 2.543 | board |  |
| pass | landscape-drive | 956x376 | 1912x752 | 2 | 2.543 | driving |  |
| pass | drive-upright | 440x796 | 660x1194 | 1.5 | 0.553 | paused |  |
| pass | drive-turned-back | 956x376 | 1434x564 | 1.5 | 2.543 | paused |  |
| pass | drive-resumed | 956x376 | 1434x564 | 1.5 | 2.543 | driving |  |
| pass | drive-other-side | 956x376 | 1195x470 | 1.25 | 2.543 | driving |  |
| pass | home-and-back | 956x376 | 1195x470 | 1.25 | 2.543 | paused |  |
| pass | home-turn-back | 440x796 | 550x995 | 1.25 | 0.553 | paused |  |
| pass | home-turn-back-turned | 956x376 | 1195x470 | 1.25 | 2.543 | paused |  |
| pass | loading-two-turns-gate | 956x376 | 1912x752 | 2 | 2.543 | title |  |
| pass | loading-two-turns-title | 956x376 | 1912x752 | 2 | 2.543 | title |  |
| **FAIL** | loading-to-upright-gate | 440x796 | 1912x752 | 2 | 2.543 | title | stretched: buffer 1912x752 (2.543) on a canvas of 440x796 (0.553)<br>camera aspect 2.543, canvas 0.553<br>buffer 1912x752 is smaller than 880x1592 (pixel ratio 2) |
| **FAIL** | loading-to-upright-title | 440x796 | 1912x752 | 2 | 2.543 | title | stretched: buffer 1912x752 (2.543) on a canvas of 440x796 (0.553)<br>camera aspect 2.543, canvas 0.553<br>buffer 1912x752 is smaller than 880x1592 (pixel ratio 2) |
| pass | title-turned | 956x376 | 1912x752 | 2 | 2.543 | title |  |
| pass | title-turned-upright | 440x796 | 880x1592 | 2 | 0.553 | title |  |

Page loads 5 for 5 cases (0 unexpected). Errors reported by the page: 0.
