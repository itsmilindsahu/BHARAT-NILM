# UK-DALE data quality checkpoint

This report describes the local archive and script-generated 15-minute staging
outputs. Counts and ratios come from
`ukdale_15min_common_appliances/manifest.json` and
`ukdale_15min_common_appliances/coverage_summary.json`.

## Archive and selected channels

- The ZIP has five house folders. One-second `mains.dat` exists for houses 1,
  2, and 5, but not houses 3 and 4. The active-mains cross-house staging set
  therefore contains three homes.
- The staging config selects the exact shared labels `kettle`, `microwave`,
  and `toaster` for houses 1, 2, and 5. This subset is for protocol review, not
  an appliance-performance claim.
- Author metadata maps the selected channels to EcoManager plug meters, and
  the dataset paper describes the appliance monitor readings as active watts.
  Other channels remain unit-unverified. The source thresholds and mappings
  are recorded in `configs/ukdale_appliance_metadata.json`.

## Timestamp and missing-data handling

- The pre-cleaning audit found one backward step of 77,515.5 seconds and 1,326
  adjacent equal-timestamp pairs in house 1 mains, and one backward step of
  about 1.7 seconds in house 2 mains. House 5 mains was strictly increasing.
- The selected policy sorts within a 48-hour reorder buffer and averages
  readings with identical timestamps before 15-minute averaging. The manifest
  records a 1,329-row duplicate reduction for house 1 mains, zero for house 2
  and house 5 mains, and the maximum backward step per stream. Any stream with
  disorder beyond the configured bound stops.
- Bins with no readings remain missing. No interpolation or coverage cutoff is
  applied. Raw and unique sample counts are retained in each staged CSV.
- Observed coverage varies by house and channel. See the complete
  `coverage_summary.json`; its ratios use nominal counts of 900 readings per
  15-minute 1-second mains bin and 150 per nominal 6-second appliance bin.
  Ratios are descriptive and do not define an acceptance threshold.

No model was trained and no research metrics were calculated. On/off thresholds
for kettle and microwave are available in the author metadata. Toaster metadata
thresholds are absent for houses 2 and 5. The metadata also warns that the
house 1 kettle and toaster sensors were swapped from 24 to 28 June 2013; the
saved config records a conservative five-day exclusion mask. No model was
trained and no research metrics were calculated.
