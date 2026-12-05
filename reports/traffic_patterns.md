# Traffic patterns (KMeans + weekday/weekend)

- KMeans on hourly traffic shape of 96 cameras: k = 2 (silhouette 0.27).
  - **Midday peak**: 70 cameras, peak at 12:00 (1.21x the camera's own average)
  - **Evening peak**: 26 cameras, peak at 17:00 (1.72x the camera's own average)
- vehicles per frame: weekend/weekday median ratio 0.79, lower on weekend at 88/96 cameras (Wilcoxon p = 1.2e-16)
- persons per frame: weekend/weekday median ratio 0.67, lower on weekend at 85/96 cameras (Wilcoxon p = 8.9e-15)
- taxis per frame (07-17): weekend/weekday median ratio 0.97, lower on weekend at 51/96 cameras (Wilcoxon p = 0.33)

Caveat: only one weekend (29-30 Aug) and Saturday afternoon was rainy, so weekend results are an observation, not a rule.