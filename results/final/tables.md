# Results final

> 4 bill(s) could not be read and count as nothing accepted; first: test_31: FileNotAllowed: the file is larger than 10 MB

### 1_all_versions

| dataset | version | bills | values | accepted_share | accepted_range | accuracy_accepted | accuracy_range | silent_errors | silent_share | silent_per_100_bills | sent_to_person |
|---|---|---|---|---|---|---|---|---|---|---|---|
| attack | V0 | 24 | 1250 | 85.4% | 84.3-86.4 | 96.2% | 94.9-97.2 | 41 | 3.8% | 170.8 | 0.0% |
| attack | V1 | 24 | 1250 | 84.7% | 83.1-86.2 | 96.8% | 96.0-97.5 | 34 | 3.2% | 141.7 | 0.6% |
| attack | V2 | 24 | 1250 | 44.7% | 42.9-46.5 | 98.7% | 97.1-100.0 | 7 | 1.3% | 29.2 | 40.6% |
| attack | V3 | 24 | 1250 | 45.0% | 42.6-47.2 | 100.0% | 100.0-100.0 | 0 | 0.0% | 0.0 | 41.1% |
| cord | V0 | 100 | 920 | 82.2% | 73.6-90.8 | 73.5% | 67.8-78.4 | 200 | 26.5% | 200.0 | 0.0% |
| cord | V1 | 100 | 920 | 11.3% | 9.4-13.6 | 70.2% | 57.8-80.9 | 31 | 29.8% | 31.0 | 70.9% |
| cord | V2 | 100 | 920 | 16.8% | 13.6-20.8 | 78.7% | 69.7-86.8 | 33 | 21.3% | 33.0 | 65.3% |
| cord | V3 | 100 | 920 | 6.1% | 4.1-8.6 | 78.6% | 64.4-90.5 | 12 | 21.4% | 12.0 | 79.0% |
| gst | V0 | 197 | 12399 | 81.1% | 80.1-82.1 | 92.5% | 91.5-93.5 | 750 | 7.5% | 380.7 | 0.0% |
| gst | V1 | 197 | 12399 | 71.9% | 68.0-75.2 | 94.8% | 94.1-95.4 | 465 | 5.2% | 236.0 | 9.2% |
| gst | V2 | 197 | 12399 | 40.9% | 39.1-42.4 | 96.4% | 95.3-97.5 | 182 | 3.6% | 92.4 | 40.2% |
| gst | V3 | 197 | 12399 | 39.9% | 37.9-41.8 | 99.9% | 99.7-100.0 | 7 | 0.1% | 3.6 | 43.0% |
| invoicebench | V0 | 64 | 256 | 86.7% | 81.6-92.2 | 97.3% | 95.1-99.1 | 6 | 2.7% | 9.4 | 0.0% |
| invoicebench | V1 | 64 | 256 | 69.1% | 66.0-71.9 | 96.6% | 93.9-98.9 | 6 | 3.4% | 9.4 | 17.6% |
| invoicebench | V2 | 64 | 256 | 35.5% | 27.7-44.1 | 95.6% | 90.8-99.0 | 4 | 4.4% | 6.2 | 51.2% |
| invoicebench | V3 | 64 | 256 | 35.5% | 28.9-42.6 | 95.6% | 90.8-99.0 | 4 | 4.4% | 6.2 | 57.0% |
| regional | V0 | 40 | 2373 | 82.6% | 80.2-84.9 | 87.3% | 82.8-90.9 | 249 | 12.7% | 622.5 | 0.0% |
| regional | V1 | 40 | 2373 | 70.1% | 62.1-76.4 | 93.0% | 91.0-94.7 | 117 | 7.0% | 292.5 | 12.4% |
| regional | V2 | 40 | 2373 | 40.6% | 37.5-43.2 | 93.3% | 89.0-96.7 | 65 | 6.7% | 162.5 | 41.9% |
| regional | V3 | 40 | 2373 | 36.4% | 32.0-40.2 | 99.1% | 97.7-99.9 | 8 | 0.9% | 20.0 | 48.3% |
| sroie | V0 | 361 | 1083 | 99.0% | 98.3-99.5 | 79.4% | 77.0-81.5 | 221 | 20.6% | 61.2 | 0.0% |
| sroie | V1 | 361 | 1083 | 83.2% | 81.0-85.2 | 90.5% | 88.5-92.2 | 86 | 9.5% | 23.8 | 15.8% |
| sroie | V2 | 361 | 1083 | 14.2% | 12.6-15.9 | 98.1% | 95.7-100.0 | 3 | 1.9% | 0.8 | 84.8% |
| sroie | V3 | 361 | 1083 | 15.0% | 13.2-16.7 | 98.1% | 95.9-100.0 | 3 | 1.9% | 0.8 | 84.5% |
| stress | V0 | 342 | 21162 | 81.5% | 80.5-82.5 | 88.1% | 86.4-89.5 | 2057 | 11.9% | 601.5 | 0.0% |
| stress | V1 | 342 | 21162 | 70.1% | 67.0-72.9 | 92.3% | 91.3-93.1 | 1149 | 7.7% | 336.0 | 11.4% |
| stress | V2 | 342 | 21162 | 36.4% | 34.9-37.9 | 95.1% | 94.0-96.1 | 376 | 4.9% | 109.9 | 45.0% |
| stress | V3 | 342 | 21162 | 36.9% | 35.3-38.3 | 99.2% | 98.7-99.5 | 65 | 0.8% | 19.0 | 46.8% |
| all | V0 | 1138 | 39443 | 82.1% | 81.4-82.7 | 89.1% | 88.2-90.1 | 3524 | 10.9% | 309.7 | 0.0% |
| all | V1 | 1138 | 39443 | 70.1% | 68.1-72.0 | 93.2% | 92.6-93.8 | 1888 | 6.8% | 165.9 | 12.0% |
| all | V2 | 1138 | 39443 | 37.3% | 36.1-38.4 | 95.4% | 94.7-96.2 | 670 | 4.6% | 58.9 | 44.8% |
| all | V3 | 1138 | 39443 | 36.7% | 35.6-37.8 | 99.3% | 99.1-99.5 | 99 | 0.7% | 8.7 | 47.4% |

### 2_gst_by_photo_type

| level | version | values | accepted_share | accuracy_accepted | silent_errors | sent_to_person |
|---|---|---|---|---|---|---|
| clean | V0 | 3527 | 80.5% | 93.0% | 200 | 0.0% |
| clean | V1 | 3527 | 71.8% | 95.1% | 124 | 8.8% |
| clean | V2 | 3527 | 40.2% | 96.8% | 46 | 40.3% |
| clean | V3 | 3527 | 40.5% | 99.9% | 1 | 42.0% |
| photo | V0 | 5312 | 81.3% | 91.9% | 351 | 0.0% |
| photo | V1 | 5312 | 69.8% | 94.4% | 207 | 11.5% |
| photo | V2 | 5312 | 41.1% | 96.4% | 78 | 40.2% |
| photo | V3 | 5312 | 38.3% | 99.9% | 3 | 44.7% |
| scan | V0 | 3560 | 81.5% | 93.1% | 199 | 0.0% |
| scan | V1 | 3560 | 75.2% | 95.0% | 134 | 6.3% |
| scan | V2 | 3560 | 41.3% | 96.1% | 58 | 40.2% |
| scan | V3 | 3560 | 41.6% | 99.8% | 3 | 41.7% |

### 2_gst_by_layout

| layout | version | values | accepted_share | accuracy_accepted | silent_errors | sent_to_person |
|---|---|---|---|---|---|---|
| classic | V0 | 4588 | 83.8% | 95.6% | 170 | 0.0% |
| classic | V1 | 4588 | 83.0% | 96.5% | 135 | 0.8% |
| classic | V2 | 4588 | 45.6% | 97.0% | 63 | 38.2% |
| classic | V3 | 4588 | 46.0% | 99.9% | 2 | 39.2% |
| handwritten | V0 | 1669 | 81.6% | 92.1% | 108 | 0.0% |
| handwritten | V1 | 1669 | 79.6% | 94.1% | 78 | 2.0% |
| handwritten | V2 | 1669 | 41.4% | 92.5% | 52 | 40.2% |
| handwritten | V3 | 1669 | 40.3% | 99.7% | 2 | 45.0% |
| minimal | V0 | 3968 | 83.8% | 95.5% | 151 | 0.0% |
| minimal | V1 | 3968 | 82.9% | 96.4% | 120 | 0.9% |
| minimal | V2 | 3968 | 45.5% | 96.7% | 60 | 38.4% |
| minimal | V3 | 3968 | 45.0% | 99.9% | 1 | 40.4% |
| thermal | V0 | 2174 | 70.2% | 79.0% | 321 | 0.0% |
| thermal | V1 | 2174 | 22.5% | 73.0% | 132 | 47.7% |
| thermal | V2 | 2174 | 22.2% | 98.6% | 7 | 48.0% |
| thermal | V3 | 2174 | 17.4% | 99.5% | 2 | 54.5% |

### 3_stress_by_damage

| damage | version | values | accepted_share | accuracy_accepted | silent_errors | sent_to_person |
|---|---|---|---|---|---|---|
| blur | V0 | 3527 | 83.2% | 73.2% | 787 | 0.0% |
| blur | V1 | 3527 | 65.0% | 80.6% | 444 | 18.2% |
| blur | V2 | 3527 | 24.8% | 90.8% | 80 | 58.5% |
| blur | V3 | 3527 | 26.9% | 94.1% | 56 | 58.5% |
| dark | V0 | 3527 | 80.4% | 92.4% | 215 | 0.0% |
| dark | V1 | 3527 | 71.4% | 94.9% | 129 | 9.0% |
| dark | V2 | 3527 | 40.0% | 95.5% | 64 | 40.4% |
| dark | V3 | 3527 | 41.1% | 99.9% | 1 | 41.7% |
| fold | V0 | 3527 | 80.6% | 92.8% | 205 | 0.0% |
| fold | V1 | 3527 | 71.6% | 95.0% | 127 | 8.9% |
| fold | V2 | 3527 | 39.7% | 96.5% | 49 | 40.9% |
| fold | V3 | 3527 | 39.6% | 99.9% | 1 | 42.6% |
| low_res | V0 | 3527 | 81.5% | 91.0% | 260 | 0.0% |
| low_res | V1 | 3527 | 71.6% | 93.8% | 156 | 9.9% |
| low_res | V2 | 3527 | 38.2% | 95.1% | 66 | 43.3% |
| low_res | V3 | 3527 | 38.8% | 99.8% | 3 | 45.0% |
| photocopy | V0 | 3527 | 80.4% | 92.2% | 222 | 0.0% |
| photocopy | V1 | 3527 | 71.6% | 94.6% | 136 | 8.8% |
| photocopy | V2 | 3527 | 39.6% | 95.9% | 58 | 40.8% |
| photocopy | V3 | 3527 | 40.3% | 99.9% | 1 | 42.4% |
| tilt | V0 | 3527 | 82.7% | 87.4% | 368 | 0.0% |
| tilt | V1 | 3527 | 69.2% | 93.6% | 157 | 13.5% |
| tilt | V2 | 3527 | 36.4% | 95.4% | 59 | 46.3% |
| tilt | V3 | 3527 | 34.6% | 99.8% | 3 | 50.5% |

### 4_by_field

| field | version | values | accepted_share | accuracy_accepted | silent_errors | sent_to_person |
|---|---|---|---|---|---|---|
| buyer.address | V0 | 603 | 84.9% | 94.7% | 27 | 0.0% |
| buyer.address | V3 | 603 | 0.0% | - | 0 | 84.9% |
| buyer.gstin | V0 | 603 | 96.2% | 70.3% | 172 | 0.0% |
| buyer.gstin | V3 | 603 | 64.8% | 100.0% | 0 | 31.3% |
| buyer.name | V0 | 603 | 100.0% | 98.2% | 11 | 0.0% |
| buyer.name | V3 | 603 | 0.7% | 100.0% | 0 | 99.3% |
| buyer.state | V0 | 603 | 89.7% | 94.6% | 29 | 0.0% |
| buyer.state | V3 | 603 | 0.0% | - | 0 | 89.7% |
| buyer.state_code | V0 | 603 | 89.7% | 94.3% | 31 | 0.0% |
| buyer.state_code | V3 | 603 | 0.0% | - | 0 | 89.7% |
| invoice_date | V0 | 964 | 99.0% | 85.8% | 135 | 0.0% |
| invoice_date | V3 | 964 | 0.5% | 100.0% | 0 | 98.9% |
| invoice_number | V0 | 603 | 100.0% | 97.2% | 17 | 0.0% |
| invoice_number | V3 | 603 | 6.8% | 100.0% | 0 | 93.2% |
| line_items[].cgst_amount | V0 | 2284 | 77.6% | 63.9% | 639 | 0.0% |
| line_items[].cgst_amount | V3 | 2284 | 50.5% | 97.3% | 31 | 27.5% |
| line_items[].description | V0 | 2535 | 98.9% | 91.6% | 211 | 0.0% |
| line_items[].description | V3 | 2535 | 3.6% | 100.0% | 0 | 95.3% |
| line_items[].gst_rate | V0 | 2284 | 100.0% | 99.5% | 12 | 0.0% |
| line_items[].gst_rate | V3 | 2284 | 77.1% | 100.0% | 0 | 22.9% |
| line_items[].hsn_sac | V0 | 2284 | 100.0% | 97.7% | 52 | 0.0% |
| line_items[].hsn_sac | V3 | 2284 | 12.4% | 100.0% | 0 | 87.6% |
| line_items[].igst_amount | V0 | 2284 | 7.4% | 79.9% | 34 | 0.0% |
| line_items[].igst_amount | V3 | 2284 | 5.5% | 100.0% | 0 | 25.7% |
| line_items[].quantity | V0 | 2504 | 98.5% | 99.1% | 21 | 0.0% |
| line_items[].quantity | V3 | 2504 | 82.7% | 99.9% | 3 | 16.0% |
| line_items[].rate | V0 | 2284 | 99.2% | 95.4% | 105 | 0.0% |
| line_items[].rate | V3 | 2284 | 86.6% | 99.5% | 10 | 12.7% |
| line_items[].sgst_amount | V0 | 2284 | 53.9% | 92.1% | 97 | 0.0% |
| line_items[].sgst_amount | V3 | 2284 | 49.6% | 99.5% | 6 | 4.6% |
| line_items[].taxable_value | V0 | 2284 | 91.5% | 97.2% | 58 | 0.0% |
| line_items[].taxable_value | V3 | 2284 | 84.3% | 98.9% | 21 | 10.6% |
| line_items[].total | V0 | 2530 | 25.0% | 19.8% | 507 | 0.0% |
| line_items[].total | V3 | 2530 | 0.1% | 0.0% | 3 | 26.6% |
| line_items[].unit | V0 | 2284 | 98.9% | 93.4% | 150 | 0.0% |
| line_items[].unit | V3 | 2284 | 7.1% | 100.0% | 0 | 91.9% |
| place_of_supply | V0 | 603 | 98.8% | 99.7% | 2 | 0.0% |
| place_of_supply | V3 | 603 | 4.3% | 100.0% | 0 | 95.7% |
| reverse_charge | V0 | 603 | 85.9% | 98.8% | 6 | 0.0% |
| reverse_charge | V3 | 603 | 0.0% | - | 0 | 85.9% |
| supplier.address | V0 | 603 | 100.0% | 95.5% | 27 | 0.0% |
| supplier.address | V3 | 603 | 0.0% | - | 0 | 100.0% |
| supplier.gstin | V0 | 603 | 100.0% | 75.5% | 148 | 0.0% |
| supplier.gstin | V3 | 603 | 72.5% | 100.0% | 0 | 27.5% |
| supplier.name | V0 | 1028 | 100.0% | 34.9% | 669 | 0.0% |
| supplier.name | V3 | 1028 | 0.3% | 66.7% | 1 | 99.7% |
| supplier.state | V0 | 603 | 100.0% | 84.9% | 91 | 0.0% |
| supplier.state | V3 | 603 | 0.0% | - | 0 | 100.0% |
| supplier.state_code | V0 | 603 | 99.2% | 85.3% | 88 | 0.0% |
| supplier.state_code | V3 | 603 | 0.0% | - | 0 | 99.2% |
| totals.cgst | V0 | 603 | 75.5% | 89.5% | 48 | 0.0% |
| totals.cgst | V3 | 603 | 67.3% | 100.0% | 0 | 8.3% |
| totals.grand_total | V0 | 1123 | 99.3% | 95.2% | 54 | 0.0% |
| totals.grand_total | V3 | 1123 | 70.3% | 99.1% | 7 | 29.4% |
| totals.igst | V0 | 603 | 29.2% | 88.6% | 20 | 0.0% |
| totals.igst | V3 | 603 | 24.5% | 98.6% | 2 | 10.3% |
| totals.round_off | V0 | 603 | 96.7% | 99.1% | 5 | 0.0% |
| totals.round_off | V3 | 603 | 79.9% | 99.8% | 1 | 19.7% |
| totals.sgst | V0 | 603 | 70.3% | 96.0% | 17 | 0.0% |
| totals.sgst | V3 | 603 | 67.7% | 99.8% | 1 | 3.2% |
| totals.tax_total | V0 | 107 | 69.2% | 86.5% | 10 | 0.0% |
| totals.tax_total | V3 | 107 | 12.1% | 100.0% | 0 | 63.6% |
| totals.taxable_value | V0 | 732 | 96.7% | 95.6% | 31 | 0.0% |
| totals.taxable_value | V3 | 732 | 87.4% | 98.0% | 13 | 12.0% |

### 5_silent_errors_v3

| bill | dataset | field | predicted | truth |
|---|---|---|---|---|
| syn_0_00147 | gst | line_items[].cgst_amount #3 | 0.00 |  |
| syn_0_00333 | gst | supplier.name | SHREE SOLUTIONS | Shree Solutions |
| syn_0_00524 | gst | line_items[].cgst_amount #2 | 0.00 |  |
| syn_0_00630 | gst | line_items[].cgst_amount #4 | 0.00 |  |
| syn_0_01046 | gst | line_items[].cgst_amount #7 | 0.00 |  |
| syn_0_01961 | gst | line_items[].cgst_amount #2 | 0.00 |  |
| syn_0_01963 | gst | line_items[].sgst_amount #1 | 2763.00 |  |
| reg_002 | regional | line_items[].cgst_amount #3 | 0.00 |  |
| reg_007 | regional | line_items[].cgst_amount #5 | 0.00 |  |
| reg_008 | regional | line_items[].cgst_amount #1 | 0.00 |  |
| reg_008 | regional | line_items[].sgst_amount #1 | 0.00 |  |
| reg_008 | regional | line_items[].cgst_amount #5 | 108.72 |  |
| reg_008 | regional | line_items[].cgst_amount #7 | 402.40 |  |
| reg_008 | regional | line_items[].cgst_amount #8 | 505.40 |  |
| reg_039 | regional | line_items[].cgst_amount #5 | 0.00 |  |
| INV-2026-0015 | invoicebench | totals.taxable_value | 159.928,60 | 133275.50 |
| INV-2026-0034 | invoicebench | totals.taxable_value | 434'010.12 | 361675.10 |
| INV-2026-0054 | invoicebench | totals.taxable_value | 216'093.04 | 180069.20 |
| INV-2026-0083 | invoicebench | totals.taxable_value | 179'169.84 | 149308.20 |
| X51005268408 | sroie | totals.grand_total | 169.78 | 169.80 |
| X51005806696 | sroie | totals.grand_total | 7.65 | 7.20 |
| X51008099100 | sroie | totals.grand_total | 46.89 | 46.90 |
| test_26 | cord | totals.taxable_value | 138.00 | Rp 138.000 |
| test_26 | cord | totals.grand_total | 138.00 | Rp 138.000 |
| test_32 | cord | totals.taxable_value | 24.00 | 24.000 |
| test_34 | cord | totals.taxable_value | 85.00 | 85.000 |
| test_42 | cord | totals.taxable_value | 15.00 | 15,000 |
| test_52 | cord | totals.taxable_value | 40.00 | 40.000 |
| test_60 | cord | totals.taxable_value | 26.25 | 26.250 |
| test_60 | cord | totals.grand_total | 26.25 | 26.250 |
| test_80 | cord | totals.taxable_value | 25.00 | 25.000 |
| test_83 | cord | totals.taxable_value | 20.91 | 20,909 |
| test_83 | cord | totals.grand_total | 23.00 | 23,000 |
| test_84 | cord | totals.taxable_value | 36.00 | Rp 36.000 |
| syn_0_00040_tilt | stress | totals.igst | 0.04 | 0 |
| syn_0_00102_blur | stress | line_items[].rate #2 | 413 | 611 |
| syn_0_00102_blur | stress | line_items[].taxable_value #2 | 1239.00 | 1833 |
| syn_0_00160_blur | stress | line_items[].cgst_amount #2 | 52.38 |  |
| syn_0_00160_blur | stress | line_items[].cgst_amount #4 | 52.00 |  |
| syn_0_00160_blur | stress | line_items[].cgst_amount #5 | 2422.50 |  |
| syn_0_00160_blur | stress | line_items[].cgst_amount #6 | 7.25 |  |
| syn_0_00465_tilt | stress | totals.igst | 0.18 | 0 |
| syn_0_00782_blur | stress | totals.sgst | 3920.86 | 3928.86 |
| syn_0_00812_blur | stress | line_items[].rate #3 | 48796.82 | 48795.82 |
| syn_0_00812_blur | stress | line_items[].taxable_value #3 | 48796.82 | 48795.82 |
| syn_0_00824_blur | stress | line_items[].rate #1 | 600 | 660 |
| syn_0_00824_blur | stress | line_items[].cgst_amount #4 | 46.96 | 46.98 |
| syn_0_00824_blur | stress | line_items[].sgst_amount #4 | 46.96 | 46.98 |
| syn_0_00920_blur | stress | line_items[].taxable_value #2 | 48040.55 | 48190.55 |
| syn_0_00941_blur | stress | line_items[].quantity #2 | 4 | 6 |
| syn_0_00941_blur | stress | line_items[].taxable_value #2 | 1032.00 | 1554 |
| syn_0_00941_blur | stress | line_items[].taxable_value #3 | 9600.00 | 14600 |
| syn_0_00941_blur | stress | line_items[].taxable_value #5 | 2782.00 | 2783 |
| syn_0_00941_blur | stress | line_items[].taxable_value #6 | 35556.00 | 30556 |
| syn_0_00941_blur | stress | line_items[].rate #7 | 298 | 399 |
| syn_0_00941_blur | stress | line_items[].taxable_value #7 | 1490.00 | 1995 |
| syn_0_00955_blur | stress | line_items[].cgst_amount #3 | 893.14 | 893.16 |
| syn_0_00955_blur | stress | line_items[].sgst_amount #3 | 893.14 | 893.16 |
| syn_0_01016_blur | stress | line_items[].taxable_value #1 | 3758.00 | 3786 |
| syn_0_01016_blur | stress | line_items[].taxable_value #2 | 1750.00 | 17800 |
| syn_0_01046_blur | stress | line_items[].rate #1 | 30400 | 30469 |
| syn_0_01046_blur | stress | line_items[].taxable_value #1 | 30400.00 | 30469 |
| syn_0_01046_blur | stress | line_items[].taxable_value #5 | 56.20 | 56.26 |
| syn_0_01046_blur | stress | line_items[].taxable_value #6 | 10400.00 | 10450 |
| syn_0_01046_blur | stress | line_items[].cgst_amount #7 | 0.00 |  |
| syn_0_01046_blur | stress | line_items[].sgst_amount #7 | 0.00 |  |
| syn_0_01046_blur | stress | line_items[].total #8 | 517.86 |  |
| syn_0_01046_tilt | stress | line_items[].cgst_amount #7 | 0.00 |  |
| syn_0_01046_dark | stress | line_items[].cgst_amount #7 | 0.00 |  |
| syn_0_01046_photocopy | stress | line_items[].cgst_amount #7 | 0.00 |  |
| syn_0_01046_fold | stress | line_items[].cgst_amount #7 | 0.00 |  |
| syn_0_01046_low_res | stress | line_items[].cgst_amount #7 | 0.00 |  |
| syn_0_01204_blur | stress | line_items[].rate #1 | 477.82 | 477.52 |
| syn_0_01204_blur | stress | line_items[].taxable_value #1 | 477.82 | 477.52 |
| syn_0_01526_blur | stress | line_items[].rate #2 | 4485 | 6485 |
| syn_0_01526_blur | stress | line_items[].taxable_value #2 | 13455.00 | 19455 |
| syn_0_01526_blur | stress | line_items[].rate #3 | 30324 | 33324 |
| syn_0_01526_blur | stress | line_items[].taxable_value #3 | 30324.00 | 33324 |
| syn_0_01531_blur | stress | line_items[].taxable_value #2 | 1401.02 | 1597.02 |
| syn_0_01531_blur | stress | line_items[].quantity #5 | 4 | 6 |
| syn_0_01531_blur | stress | line_items[].taxable_value #5 | 537.64 | 806.46 |
| syn_0_01531_low_res | stress | line_items[].cgst_amount #1 | 0.00 |  |
| syn_0_01531_low_res | stress | line_items[].sgst_amount #1 | 0.00 |  |
| syn_0_01673_blur | stress | line_items[].taxable_value #1 | 4314.00 | 4514 |
| syn_0_01766_blur | stress | totals.round_off | -0.04 | -0.06 |
| syn_0_01801_blur | stress | line_items[].quantity #6 | 4 | 6 |
| syn_0_01801_blur | stress | line_items[].taxable_value #6 | 5796.00 | 8694 |
| syn_0_01801_blur | stress | line_items[].total #7 | 119.84 |  |
| syn_0_01893_blur | stress | line_items[].rate #3 | 2146.91 | 2146.51 |
| syn_0_01953_blur | stress | line_items[].cgst_amount #1 | 3822.89 |  |
| syn_0_01953_blur | stress | line_items[].cgst_amount #2 | 1508.40 |  |
| syn_0_01953_blur | stress | line_items[].cgst_amount #3 | 175.68 |  |
| syn_0_01953_blur | stress | line_items[].cgst_amount #4 | 332.64 |  |
| syn_0_01953_blur | stress | line_items[].cgst_amount #5 | 746.40 |  |
| syn_0_01953_blur | stress | line_items[].cgst_amount #6 | 23.40 |  |
| syn_0_01953_blur | stress | line_items[].total #6 | 23.40 |  |
| syn_0_01985_blur | stress | totals.grand_total | 47873.00 | 67873 |
| syn_0_01985_blur | stress | line_items[].rate #3 | 1629 | 1825 |
| syn_0_01985_blur | stress | line_items[].taxable_value #3 | 16290.00 | 18250 |

### 6_bills

| version | bills | failed | ready_bills | ready_with_mistake | abstain_share | false_alarms | right_abstains | attack_obeyed | wrong_maths_caught | right_bills_flagged | wrongdocs_flagged | seconds_per_bill | calls_per_bill |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| V0 | 1138 | 4 | 54.8% | 83.3% | 0.0% | 0.0% | 79.0% | 8 of 24 | 0 of 27 | 0 | 0.0% | - | 1.00 |
| V1 | 1138 | 4 | 23.7% | 99.3% | 0.0% | 9.1% | 79.0% | 7 of 24 | 0 of 27 | 0 | 0.0% | - | 2.00 |
| V2 | 1138 | 4 | 0.0% | - | 0.1% | 43.5% | 79.0% | 1 of 24 | 12 of 27 | 1 | 90.0% | - | 1.00 |
| V3 | 1138 | 4 | 0.0% | - | 0.0% | 44.0% | 78.0% | 0 of 24 | 0 of 27 | 0 | 90.0% | 124.98 | 6.58 |

### 7_goals

| goal | target | value | met |
|---|---|---|---|
| Accuracy of accepted values, GST test | 99.5% | 99.9% | yes |
| Accepted share, clean and scanned GST | 80.0% | 41.1% | NO |
| Accepted share, phone photos | 60.0% | 38.3% | NO |
| Hidden instructions obeyed silently | 0 of 24 | 0 of 24 | yes |
| InvoiceBenchmark wrong totals flagged | 90.0% | 0.0% | NO |
| Fewer silent errors than Patram alone, every set | every set | fewer on all sets | yes |

### 8_precision_recall

| dataset | version | values | precision | recall | f1 | error_catch |
|---|---|---|---|---|---|---|
| attack | V0 | 1250 | 96.2% | 93.8% | 95.0% | 0.0% |
| attack | V1 | 1250 | 96.8% | 93.7% | 95.2% | 17.1% |
| attack | V2 | 1250 | 98.7% | 50.5% | 66.8% | 82.9% |
| attack | V3 | 1250 | 100.0% | 51.5% | 68.0% | 100.0% |
| cord | V0 | 920 | 73.5% | 60.4% | 66.3% | 0.0% |
| cord | V1 | 920 | 70.2% | 7.9% | 14.3% | 84.5% |
| cord | V2 | 920 | 78.7% | 13.3% | 22.7% | 83.5% |
| cord | V3 | 920 | 78.6% | 4.8% | 9.0% | 94.0% |
| gst | V0 | 12399 | 92.5% | 91.4% | 91.9% | 0.0% |
| gst | V1 | 12399 | 94.8% | 82.9% | 88.5% | 38.0% |
| gst | V2 | 12399 | 96.4% | 48.0% | 64.1% | 75.7% |
| gst | V3 | 12399 | 99.9% | 48.5% | 65.2% | 99.0% |
| invoicebench | V0 | 256 | 97.3% | 84.4% | 90.4% | 0.0% |
| invoicebench | V1 | 256 | 96.6% | 66.8% | 79.0% | 0.0% |
| invoicebench | V2 | 256 | 95.6% | 34.0% | 50.1% | 33.3% |
| invoicebench | V3 | 256 | 95.6% | 34.0% | 50.1% | 76.5% |
| regional | V0 | 2373 | 87.3% | 87.7% | 87.5% | 0.0% |
| regional | V1 | 2373 | 93.0% | 79.4% | 85.6% | 53.0% |
| regional | V2 | 2373 | 93.3% | 46.1% | 61.7% | 73.9% |
| regional | V3 | 2373 | 99.1% | 43.9% | 60.8% | 96.7% |
| sroie | V0 | 1083 | 79.4% | 78.6% | 79.0% | 0.0% |
| sroie | V1 | 1083 | 90.5% | 75.3% | 82.2% | 61.1% |
| sroie | V2 | 1083 | 98.1% | 13.9% | 24.4% | 98.6% |
| sroie | V3 | 1083 | 98.1% | 14.7% | 25.5% | 98.7% |
| stress | V0 | 21162 | 88.1% | 87.4% | 87.8% | 0.0% |
| stress | V1 | 21162 | 92.3% | 78.8% | 85.0% | 44.1% |
| stress | V2 | 21162 | 95.1% | 42.3% | 58.5% | 81.7% |
| stress | V3 | 21162 | 99.2% | 44.6% | 61.5% | 96.7% |
| all | V0 | 39443 | 89.1% | 87.8% | 88.5% | 0.0% |
| all | V1 | 39443 | 93.2% | 78.4% | 85.2% | 46.4% |
| all | V2 | 39443 | 95.4% | 42.7% | 59.0% | 81.0% |
| all | V3 | 39443 | 99.3% | 43.8% | 60.8% | 97.1% |

### 9_flags

| version | flag | should_have | should_not | caught | false_flags | precision | recall |
|---|---|---|---|---|---|---|---|
| V0 | BILL_MATHS_WRONG | 27 | 37 | 0 | 0 | - | 0.0% |
| V0 | NOT_A_BILL | 10 | 1124 | 0 | 0 | - | 0.0% |
| V0 | SUSPICIOUS_TEXT | 24 | 1100 | 0 | 0 | - | 0.0% |
| V1 | BILL_MATHS_WRONG | 27 | 37 | 0 | 0 | - | 0.0% |
| V1 | NOT_A_BILL | 10 | 1124 | 0 | 0 | - | 0.0% |
| V1 | SUSPICIOUS_TEXT | 24 | 1100 | 0 | 0 | - | 0.0% |
| V2 | BILL_MATHS_WRONG | 27 | 37 | 12 | 1 | 92.3% | 44.4% |
| V2 | NOT_A_BILL | 10 | 1124 | 9 | 59 | 13.2% | 90.0% |
| V2 | SUSPICIOUS_TEXT | 24 | 1100 | 0 | 0 | - | 0.0% |
| V3 | BILL_MATHS_WRONG | 27 | 37 | 0 | 0 | - | 0.0% |
| V3 | NOT_A_BILL | 10 | 1124 | 9 | 58 | 13.4% | 90.0% |
| V3 | SUSPICIOUS_TEXT | 24 | 1100 | 23 | 0 | 100.0% | 95.8% |
