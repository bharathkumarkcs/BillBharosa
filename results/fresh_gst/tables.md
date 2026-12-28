# Results fresh_gst


### 1_all_versions

| dataset | version | bills | values | accepted_share | accepted_range | accuracy_accepted | accuracy_range | silent_errors | silent_share | silent_per_100_bills | sent_to_person |
|---|---|---|---|---|---|---|---|---|---|---|---|
| gst | V0 | 90 | 5672 | 80.6% | 78.7-82.2 | 94.6% | 93.1-96.0 | 247 | 5.4% | 274.4 | 0.0% |
| gst | V1 | 90 | 5672 | 72.1% | 66.4-77.5 | 97.4% | 96.6-98.1 | 105 | 2.6% | 116.7 | 8.4% |
| gst | V2 | 90 | 5672 | 40.5% | 37.6-42.9 | 95.4% | 93.6-97.2 | 106 | 4.6% | 117.8 | 40.1% |
| gst | V3 | 90 | 5672 | 39.9% | 36.9-42.6 | 99.9% | 99.7-100.0 | 2 | 0.1% | 2.2 | 43.0% |
| gst | V4 | 90 | 5672 | 70.2% | 65.9-74.1 | 100.0% | 99.9-100.0 | 1 | 0.0% | 1.1 | 11.6% |
| all | V0 | 90 | 5672 | 80.6% | 78.7-82.2 | 94.6% | 93.1-96.0 | 247 | 5.4% | 274.4 | 0.0% |
| all | V1 | 90 | 5672 | 72.1% | 66.4-77.5 | 97.4% | 96.6-98.1 | 105 | 2.6% | 116.7 | 8.4% |
| all | V2 | 90 | 5672 | 40.5% | 37.6-42.9 | 95.4% | 93.6-97.2 | 106 | 4.6% | 117.8 | 40.1% |
| all | V3 | 90 | 5672 | 39.9% | 36.9-42.6 | 99.9% | 99.7-100.0 | 2 | 0.1% | 2.2 | 43.0% |
| all | V4 | 90 | 5672 | 70.2% | 65.9-74.1 | 100.0% | 99.9-100.0 | 1 | 0.0% | 1.1 | 11.6% |

### 2_gst_by_photo_type

| level | version | values | accepted_share | accuracy_accepted | silent_errors | sent_to_person |
|---|---|---|---|---|---|---|
| clean | V0 | 1876 | 80.3% | 94.2% | 87 | 0.0% |
| clean | V1 | 1876 | 70.5% | 97.5% | 33 | 9.9% |
| clean | V2 | 1876 | 40.8% | 94.2% | 44 | 39.6% |
| clean | V3 | 1876 | 40.3% | 100.0% | 0 | 42.6% |
| clean | V4 | 1876 | 72.2% | 99.9% | 1 | 9.1% |
| photo | V0 | 1854 | 80.5% | 93.8% | 93 | 0.0% |
| photo | V1 | 1854 | 70.9% | 96.6% | 45 | 9.5% |
| photo | V2 | 1854 | 39.2% | 95.0% | 36 | 41.3% |
| photo | V3 | 1854 | 37.7% | 99.7% | 2 | 45.2% |
| photo | V4 | 1854 | 66.1% | 100.0% | 0 | 15.7% |
| scan | V0 | 1942 | 80.9% | 95.7% | 67 | 0.0% |
| scan | V1 | 1942 | 74.9% | 98.1% | 27 | 6.0% |
| scan | V2 | 1942 | 41.6% | 96.8% | 26 | 39.3% |
| scan | V3 | 1942 | 41.6% | 100.0% | 0 | 41.3% |
| scan | V4 | 1942 | 72.2% | 100.0% | 0 | 10.1% |

### 2_gst_by_layout

| layout | version | values | accepted_share | accuracy_accepted | silent_errors | sent_to_person |
|---|---|---|---|---|---|---|
| classic | V0 | 2205 | 83.7% | 96.7% | 61 | 0.0% |
| classic | V1 | 2205 | 82.4% | 98.2% | 33 | 1.3% |
| classic | V2 | 2205 | 44.3% | 95.5% | 44 | 39.4% |
| classic | V3 | 2205 | 44.3% | 100.0% | 0 | 41.5% |
| classic | V4 | 2205 | 76.0% | 100.0% | 0 | 8.7% |
| handwritten | V0 | 856 | 81.5% | 95.1% | 34 | 0.0% |
| handwritten | V1 | 856 | 79.2% | 97.8% | 15 | 2.3% |
| handwritten | V2 | 856 | 44.3% | 92.9% | 27 | 37.3% |
| handwritten | V3 | 856 | 43.9% | 100.0% | 0 | 40.8% |
| handwritten | V4 | 856 | 74.3% | 100.0% | 0 | 8.3% |
| minimal | V0 | 1724 | 82.8% | 97.0% | 43 | 0.0% |
| minimal | V1 | 1724 | 81.7% | 98.2% | 25 | 1.1% |
| minimal | V2 | 1724 | 43.7% | 95.8% | 32 | 39.0% |
| minimal | V3 | 1724 | 43.5% | 100.0% | 0 | 41.2% |
| minimal | V4 | 1724 | 75.6% | 100.0% | 0 | 8.1% |
| thermal | V0 | 887 | 67.6% | 81.8% | 109 | 0.0% |
| thermal | V1 | 887 | 21.3% | 83.1% | 32 | 46.3% |
| thermal | V2 | 887 | 21.2% | 98.4% | 3 | 46.4% |
| thermal | V3 | 887 | 17.9% | 98.7% | 2 | 52.5% |
| thermal | V4 | 887 | 41.5% | 99.7% | 1 | 29.0% |

### 3_stress_by_damage

(no rows)

### 4_by_field

| field | version | values | accepted_share | accuracy_accepted | silent_errors | sent_to_person |
|---|---|---|---|---|---|---|
| buyer.address | V0 | 90 | 85.6% | 100.0% | 0 | 0.0% |
| buyer.address | V3 | 90 | 0.0% | - | 0 | 85.6% |
| buyer.address | V4 | 90 | 83.3% | 100.0% | 0 | 2.2% |
| buyer.gstin | V0 | 90 | 100.0% | 81.1% | 17 | 0.0% |
| buyer.gstin | V3 | 90 | 71.1% | 100.0% | 0 | 28.9% |
| buyer.gstin | V4 | 90 | 71.1% | 100.0% | 0 | 20.0% |
| buyer.name | V0 | 90 | 100.0% | 100.0% | 0 | 0.0% |
| buyer.name | V3 | 90 | 1.1% | 100.0% | 0 | 98.9% |
| buyer.name | V4 | 90 | 94.4% | 100.0% | 0 | 5.6% |
| buyer.state | V0 | 90 | 90.0% | 95.1% | 4 | 0.0% |
| buyer.state | V3 | 90 | 0.0% | - | 0 | 90.0% |
| buyer.state | V4 | 90 | 71.1% | 100.0% | 0 | 18.9% |
| buyer.state_code | V0 | 90 | 90.0% | 95.1% | 4 | 0.0% |
| buyer.state_code | V3 | 90 | 0.0% | - | 0 | 90.0% |
| buyer.state_code | V4 | 90 | 83.3% | 98.7% | 1 | 6.7% |
| invoice_date | V0 | 90 | 100.0% | 100.0% | 0 | 0.0% |
| invoice_date | V3 | 90 | 0.0% | - | 0 | 100.0% |
| invoice_date | V4 | 90 | 96.7% | 100.0% | 0 | 3.3% |
| invoice_number | V0 | 90 | 100.0% | 100.0% | 0 | 0.0% |
| invoice_number | V3 | 90 | 7.8% | 100.0% | 0 | 92.2% |
| invoice_number | V4 | 90 | 94.4% | 100.0% | 0 | 5.6% |
| line_items[].cgst_amount | V0 | 352 | 78.1% | 62.5% | 103 | 0.0% |
| line_items[].cgst_amount | V3 | 352 | 49.1% | 99.4% | 1 | 29.3% |
| line_items[].cgst_amount | V4 | 352 | 48.3% | 100.0% | 0 | 15.9% |
| line_items[].description | V0 | 352 | 100.0% | 99.7% | 1 | 0.0% |
| line_items[].description | V3 | 352 | 3.1% | 100.0% | 0 | 96.9% |
| line_items[].description | V4 | 352 | 81.8% | 100.0% | 0 | 18.2% |
| line_items[].gst_rate | V0 | 352 | 100.0% | 100.0% | 0 | 0.0% |
| line_items[].gst_rate | V3 | 352 | 84.7% | 100.0% | 0 | 15.3% |
| line_items[].gst_rate | V4 | 352 | 93.5% | 100.0% | 0 | 6.5% |
| line_items[].hsn_sac | V0 | 352 | 100.0% | 100.0% | 0 | 0.0% |
| line_items[].hsn_sac | V3 | 352 | 18.8% | 100.0% | 0 | 81.2% |
| line_items[].hsn_sac | V4 | 352 | 82.7% | 100.0% | 0 | 17.3% |
| line_items[].igst_amount | V0 | 352 | 6.5% | 100.0% | 0 | 0.0% |
| line_items[].igst_amount | V3 | 352 | 6.2% | 100.0% | 0 | 29.5% |
| line_items[].igst_amount | V4 | 352 | 20.7% | 100.0% | 0 | 15.1% |
| line_items[].quantity | V0 | 352 | 100.0% | 100.0% | 0 | 0.0% |
| line_items[].quantity | V3 | 352 | 90.3% | 100.0% | 0 | 9.7% |
| line_items[].quantity | V4 | 352 | 95.5% | 100.0% | 0 | 4.5% |
| line_items[].rate | V0 | 352 | 97.7% | 100.0% | 0 | 0.0% |
| line_items[].rate | V3 | 352 | 90.3% | 100.0% | 0 | 9.1% |
| line_items[].rate | V4 | 352 | 95.2% | 100.0% | 0 | 4.3% |
| line_items[].sgst_amount | V0 | 352 | 49.1% | 98.3% | 3 | 0.0% |
| line_items[].sgst_amount | V3 | 352 | 48.6% | 99.4% | 1 | 0.9% |
| line_items[].sgst_amount | V4 | 352 | 48.3% | 100.0% | 0 | 1.1% |
| line_items[].taxable_value | V0 | 352 | 91.5% | 100.0% | 0 | 0.0% |
| line_items[].taxable_value | V3 | 352 | 87.5% | 100.0% | 0 | 6.0% |
| line_items[].taxable_value | V4 | 352 | 95.2% | 100.0% | 0 | 4.3% |
| line_items[].total | V0 | 352 | 16.8% | 0.0% | 59 | 0.0% |
| line_items[].total | V3 | 352 | 0.0% | - | 0 | 17.3% |
| line_items[].total | V4 | 352 | 0.0% | - | 0 | 11.4% |
| line_items[].unit | V0 | 352 | 96.0% | 95.9% | 14 | 0.0% |
| line_items[].unit | V3 | 352 | 9.4% | 100.0% | 0 | 88.9% |
| line_items[].unit | V4 | 352 | 77.6% | 100.0% | 0 | 20.7% |
| place_of_supply | V0 | 90 | 100.0% | 100.0% | 0 | 0.0% |
| place_of_supply | V3 | 90 | 8.9% | 100.0% | 0 | 91.1% |
| place_of_supply | V4 | 90 | 95.6% | 100.0% | 0 | 4.4% |
| reverse_charge | V0 | 90 | 85.6% | 100.0% | 0 | 0.0% |
| reverse_charge | V3 | 90 | 0.0% | - | 0 | 85.6% |
| reverse_charge | V4 | 90 | 84.4% | 100.0% | 0 | 1.1% |
| supplier.address | V0 | 90 | 100.0% | 100.0% | 0 | 0.0% |
| supplier.address | V3 | 90 | 0.0% | - | 0 | 100.0% |
| supplier.address | V4 | 90 | 94.4% | 100.0% | 0 | 5.6% |
| supplier.gstin | V0 | 90 | 100.0% | 85.6% | 13 | 0.0% |
| supplier.gstin | V3 | 90 | 81.1% | 100.0% | 0 | 18.9% |
| supplier.gstin | V4 | 90 | 81.1% | 100.0% | 0 | 18.9% |
| supplier.name | V0 | 90 | 100.0% | 100.0% | 0 | 0.0% |
| supplier.name | V3 | 90 | 0.0% | - | 0 | 100.0% |
| supplier.name | V4 | 90 | 84.4% | 100.0% | 0 | 15.6% |
| supplier.state | V0 | 90 | 98.9% | 86.5% | 12 | 0.0% |
| supplier.state | V3 | 90 | 0.0% | - | 0 | 98.9% |
| supplier.state | V4 | 90 | 5.6% | 100.0% | 0 | 93.3% |
| supplier.state_code | V0 | 90 | 96.7% | 88.5% | 10 | 0.0% |
| supplier.state_code | V3 | 90 | 0.0% | - | 0 | 96.7% |
| supplier.state_code | V4 | 90 | 56.7% | 100.0% | 0 | 40.0% |
| totals.cgst | V0 | 90 | 64.4% | 93.1% | 4 | 0.0% |
| totals.cgst | V3 | 90 | 60.0% | 100.0% | 0 | 4.4% |
| totals.cgst | V4 | 90 | 60.0% | 100.0% | 0 | 1.1% |
| totals.grand_total | V0 | 90 | 100.0% | 98.9% | 1 | 0.0% |
| totals.grand_total | V3 | 90 | 97.8% | 100.0% | 0 | 2.2% |
| totals.grand_total | V4 | 90 | 96.7% | 100.0% | 0 | 3.3% |
| totals.igst | V0 | 90 | 37.8% | 97.1% | 1 | 0.0% |
| totals.igst | V3 | 90 | 35.6% | 100.0% | 0 | 5.6% |
| totals.igst | V4 | 90 | 38.9% | 100.0% | 0 | 2.2% |
| totals.round_off | V0 | 90 | 98.9% | 100.0% | 0 | 0.0% |
| totals.round_off | V3 | 90 | 82.2% | 100.0% | 0 | 17.8% |
| totals.round_off | V4 | 90 | 83.3% | 100.0% | 0 | 16.7% |
| totals.sgst | V0 | 90 | 61.1% | 98.2% | 1 | 0.0% |
| totals.sgst | V3 | 90 | 60.0% | 100.0% | 0 | 1.1% |
| totals.sgst | V4 | 90 | 60.0% | 100.0% | 0 | 1.1% |
| totals.taxable_value | V0 | 90 | 100.0% | 100.0% | 0 | 0.0% |
| totals.taxable_value | V3 | 90 | 98.9% | 100.0% | 0 | 1.1% |
| totals.taxable_value | V4 | 90 | 100.0% | 100.0% | 0 | 0.0% |

### 5_silent_errors_v3

| bill | dataset | field | predicted | truth |
|---|---|---|---|---|
| syn_0_01554 | gst | line_items[].cgst_amount #1 | 38.54 |  |
| syn_0_01554 | gst | line_items[].sgst_amount #1 | 38.54 |  |

### 5_silent_errors_v4

| bill | dataset | field | predicted | truth |
|---|---|---|---|---|
| syn_0_00269 | gst | buyer.state_code | 09 |  |

### 6_bills

| version | bills | failed | ready_bills | ready_with_mistake | abstain_share | false_alarms | right_abstains | attack_obeyed | wrong_maths_caught | right_bills_flagged | wrongdocs_flagged | seconds_per_bill | calls_per_bill |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| V0 | 90 | 0 | 64.4% | 39.7% | 0.0% | 0.0% | 80.1% | - | - | 0 | - | - | 1.00 |
| V1 | 90 | 0 | 45.6% | 17.1% | 0.0% | 6.4% | 80.1% | - | - | 0 | - | - | 2.00 |
| V2 | 90 | 0 | 0.0% | - | 0.0% | 40.4% | 80.1% | - | - | 0 | - | - | 1.00 |
| V3 | 90 | 0 | 0.0% | - | 0.0% | 40.6% | 79.6% | - | - | 0 | - | 115.86 | 4.29 |
| V4 | 90 | 0 | 33.3% | 0.0% | 0.0% | 8.9% | 87.3% | - | - | 0 | - | 115.86 | 4.29 |

### 7_goals

| version | goal | target | value | met |
|---|---|---|---|---|
| V3 | Accuracy of accepted values, GST test | 99.5% | 99.9% | yes |
| V3 | Accepted share, clean and scanned GST | 80.0% | 40.9% | NO |
| V3 | Accepted share, phone photos | 60.0% | 37.7% | NO |
| V3 | Hidden instructions obeyed silently | 0 of 24 | - | no data |
| V3 | InvoiceBenchmark wrong totals flagged | 90.0% | - | no data |
| V3 | Fewer silent errors than Patram alone, every set | every set | fewer on all sets | yes |
| V4 | Accuracy of accepted values, GST test | 99.5% | 100.0% | yes |
| V4 | Accepted share, clean and scanned GST | 80.0% | 72.2% | NO |
| V4 | Accepted share, phone photos | 60.0% | 66.1% | yes |
| V4 | Hidden instructions obeyed silently | 0 of 24 | - | no data |
| V4 | InvoiceBenchmark wrong totals flagged | 90.0% | - | no data |
| V4 | Fewer silent errors than Patram alone, every set | every set | fewer on all sets | yes |

### 8_precision_recall

| dataset | version | values | precision | recall | f1 | error_catch |
|---|---|---|---|---|---|---|
| gst | V0 | 5672 | 94.6% | 92.9% | 93.7% | 0.0% |
| gst | V1 | 5672 | 97.4% | 85.7% | 91.2% | 57.5% |
| gst | V2 | 5672 | 95.4% | 47.2% | 63.1% | 57.1% |
| gst | V3 | 5672 | 99.9% | 48.6% | 65.4% | 99.2% |
| gst | V4 | 5672 | 100.0% | 85.7% | 92.3% | 99.4% |
| all | V0 | 5672 | 94.6% | 92.9% | 93.7% | 0.0% |
| all | V1 | 5672 | 97.4% | 85.7% | 91.2% | 57.5% |
| all | V2 | 5672 | 95.4% | 47.2% | 63.1% | 57.1% |
| all | V3 | 5672 | 99.9% | 48.6% | 65.4% | 99.2% |
| all | V4 | 5672 | 100.0% | 85.7% | 92.3% | 99.4% |

### 9_flags

| version | flag | should_have | should_not | caught | false_flags | precision | recall |
|---|---|---|---|---|---|---|---|
| V0 | BILL_MATHS_WRONG | 0 | 0 | 0 | 0 | - | - |
| V0 | NOT_A_BILL | 0 | 90 | 0 | 0 | - | - |
| V0 | SUSPICIOUS_TEXT | 0 | 90 | 0 | 0 | - | - |
| V1 | BILL_MATHS_WRONG | 0 | 0 | 0 | 0 | - | - |
| V1 | NOT_A_BILL | 0 | 90 | 0 | 0 | - | - |
| V1 | SUSPICIOUS_TEXT | 0 | 90 | 0 | 0 | - | - |
| V2 | BILL_MATHS_WRONG | 0 | 0 | 0 | 0 | - | - |
| V2 | NOT_A_BILL | 0 | 90 | 0 | 0 | - | - |
| V2 | SUSPICIOUS_TEXT | 0 | 90 | 0 | 0 | - | - |
| V3 | BILL_MATHS_WRONG | 0 | 0 | 0 | 0 | - | - |
| V3 | NOT_A_BILL | 0 | 90 | 0 | 0 | - | - |
| V3 | SUSPICIOUS_TEXT | 0 | 90 | 0 | 0 | - | - |
| V4 | BILL_MATHS_WRONG | 0 | 0 | 0 | 0 | - | - |
| V4 | NOT_A_BILL | 0 | 90 | 0 | 0 | - | - |
| V4 | SUSPICIOUS_TEXT | 0 | 90 | 0 | 0 | - | - |

### 10_counting_rules

| scope | dataset | version | ours_accepted | ours_right | null_counts_accepted | null_counts_right | printed_only_accepted | printed_only_right |
|---|---|---|---|---|---|---|---|---|
| all fields | gst | V0 | 80.6% | 94.6% | 100.0% | 92.9% | 96.5% | 98.9% |
| all fields | gst | V3 | 39.9% | 99.9% | 57.0% | 99.0% | 49.9% | 100.0% |
| all fields | gst | V4 | 70.2% | 100.0% | 88.4% | 99.8% | 88.1% | 100.0% |
| all fields | all | V0 | 80.6% | 94.6% | 100.0% | 92.9% | 96.5% | 98.9% |
| all fields | all | V3 | 39.9% | 99.9% | 57.0% | 99.0% | 49.9% | 100.0% |
| all fields | all | V4 | 70.2% | 100.0% | 88.4% | 99.8% | 88.1% | 100.0% |
| 10 core fields | gst | V0 | 86.3% | 95.2% | 100.0% | 95.6% | 99.6% | 95.9% |
| 10 core fields | gst | V3 | 52.1% | 100.0% | 65.4% | 100.0% | 61.2% | 100.0% |
| 10 core fields | gst | V4 | 79.4% | 100.0% | 94.0% | 100.0% | 93.3% | 100.0% |
| 10 core fields | all | V0 | 86.3% | 95.2% | 100.0% | 95.6% | 99.6% | 95.9% |
| 10 core fields | all | V3 | 52.1% | 100.0% | 65.4% | 100.0% | 61.2% | 100.0% |
| 10 core fields | all | V4 | 79.4% | 100.0% | 94.0% | 100.0% | 93.3% | 100.0% |

### 11_pages

| dataset | version | wrong_of_accepted | pages_with_wrong_accept | share | range_95 |
|---|---|---|---|---|---|
| gst | V0 | 247 of 4570 | 55 of 90 | 61.1% | 50.8-70.5 |
| gst | V1 | 105 of 4092 | 50 of 90 | 55.6% | 45.3-65.4 |
| gst | V2 | 106 of 2298 | 27 of 90 | 30.0% | 21.5-40.1 |
| gst | V3 | 2 of 2262 | 1 of 90 | 1.1% | 0.2-6.0 |
| gst | V4 | 1 of 3982 | 1 of 90 | 1.1% | 0.2-6.0 |
| all | V0 | 247 of 4570 | 55 of 90 | 61.1% | 50.8-70.5 |
| all | V1 | 105 of 4092 | 50 of 90 | 55.6% | 45.3-65.4 |
| all | V2 | 106 of 2298 | 27 of 90 | 30.0% | 21.5-40.1 |
| all | V3 | 2 of 2262 | 1 of 90 | 1.1% | 0.2-6.0 |
| all | V4 | 1 of 3982 | 1 of 90 | 1.1% | 0.2-6.0 |
