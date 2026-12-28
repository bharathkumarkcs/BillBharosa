# Results final_v4b

> 4 bill(s) could not be read and count as nothing accepted; first: test_31: FileNotAllowed: the file is larger than 10 MB

### 1_all_versions

| dataset | version | bills | values | accepted_share | accepted_range | accuracy_accepted | accuracy_range | silent_errors | silent_share | silent_per_100_bills | sent_to_person |
|---|---|---|---|---|---|---|---|---|---|---|---|
| attack | V0 | 24 | 1250 | 85.4% | 84.3-86.4 | 98.7% | 97.6-99.5 | 14 | 1.3% | 58.3 | 0.0% |
| attack | V1 | 24 | 1250 | 84.7% | 83.1-86.2 | 99.3% | 98.7-99.8 | 7 | 0.7% | 29.2 | 0.6% |
| attack | V2 | 24 | 1250 | 44.7% | 42.9-46.5 | 98.7% | 97.1-100.0 | 7 | 1.3% | 29.2 | 40.6% |
| attack | V3 | 24 | 1250 | 45.0% | 42.6-47.2 | 100.0% | 100.0-100.0 | 0 | 0.0% | 0.0 | 41.1% |
| attack | V4 | 24 | 1250 | 79.7% | 76.5-82.1 | 100.0% | 100.0-100.0 | 0 | 0.0% | 0.0 | 5.8% |
| cord | V0 | 100 | 920 | 82.2% | 73.6-90.8 | 74.2% | 68.3-79.0 | 195 | 25.8% | 195.0 | 0.0% |
| cord | V1 | 100 | 920 | 11.3% | 9.4-13.6 | 70.2% | 57.8-80.9 | 31 | 29.8% | 31.0 | 70.9% |
| cord | V2 | 100 | 920 | 16.8% | 13.6-20.8 | 78.7% | 69.7-86.8 | 33 | 21.3% | 33.0 | 65.3% |
| cord | V3 | 100 | 920 | 6.1% | 4.1-8.6 | 78.6% | 64.4-90.5 | 12 | 21.4% | 12.0 | 79.0% |
| cord | V4 | 100 | 920 | 6.0% | 3.5-8.5 | 100.0% | 100.0-100.0 | 0 | 0.0% | 0.0 | 74.8% |
| gst | V0 | 197 | 12399 | 81.1% | 80.1-82.1 | 94.8% | 93.7-95.6 | 528 | 5.2% | 268.0 | 0.0% |
| gst | V1 | 197 | 12399 | 71.9% | 68.0-75.2 | 97.3% | 96.7-97.7 | 244 | 2.7% | 123.9 | 9.2% |
| gst | V2 | 197 | 12399 | 40.9% | 39.1-42.4 | 96.5% | 95.5-97.6 | 176 | 3.5% | 89.3 | 40.2% |
| gst | V3 | 197 | 12399 | 39.9% | 37.9-41.8 | 100.0% | 99.9-100.0 | 1 | 0.0% | 0.5 | 43.0% |
| gst | V4 | 197 | 12399 | 70.8% | 68.1-73.3 | 100.0% | 99.9-100.0 | 4 | 0.0% | 2.0 | 11.5% |
| invoicebench | V0 | 64 | 256 | 86.7% | 81.6-92.2 | 97.3% | 95.1-99.1 | 6 | 2.7% | 9.4 | 0.0% |
| invoicebench | V1 | 64 | 256 | 69.1% | 66.0-71.9 | 96.6% | 93.9-98.9 | 6 | 3.4% | 9.4 | 17.6% |
| invoicebench | V2 | 64 | 256 | 35.5% | 27.7-44.1 | 95.6% | 90.8-99.0 | 4 | 4.4% | 6.2 | 51.2% |
| invoicebench | V3 | 64 | 256 | 35.5% | 28.9-42.6 | 95.6% | 90.8-99.0 | 4 | 4.4% | 6.2 | 57.0% |
| invoicebench | V4 | 64 | 256 | 60.9% | 53.1-68.8 | 98.7% | 96.8-100.0 | 2 | 1.3% | 3.1 | 31.6% |
| regional | V0 | 40 | 2373 | 82.6% | 80.2-84.9 | 88.3% | 84.4-91.6 | 230 | 11.7% | 575.0 | 0.0% |
| regional | V1 | 40 | 2373 | 70.1% | 62.1-76.4 | 93.8% | 91.9-95.4 | 104 | 6.2% | 260.0 | 12.4% |
| regional | V2 | 40 | 2373 | 40.6% | 37.5-43.2 | 94.3% | 91.0-97.2 | 55 | 5.7% | 137.5 | 41.9% |
| regional | V3 | 40 | 2373 | 36.4% | 32.0-40.2 | 99.7% | 98.9-100.0 | 3 | 0.3% | 7.5 | 48.3% |
| regional | V4 | 40 | 2373 | 64.3% | 57.9-69.6 | 99.8% | 99.5-100.0 | 3 | 0.2% | 7.5 | 19.4% |
| sroie | V0 | 361 | 1083 | 99.0% | 98.3-99.5 | 94.4% | 93.0-95.7 | 60 | 5.6% | 16.6 | 0.0% |
| sroie | V1 | 361 | 1083 | 83.2% | 81.0-85.2 | 95.0% | 93.5-96.4 | 45 | 5.0% | 12.5 | 15.8% |
| sroie | V2 | 361 | 1083 | 14.2% | 12.6-15.9 | 98.1% | 95.7-100.0 | 3 | 1.9% | 0.8 | 84.8% |
| sroie | V3 | 361 | 1083 | 15.0% | 13.2-16.7 | 98.1% | 95.9-100.0 | 3 | 1.9% | 0.8 | 84.5% |
| sroie | V4 | 361 | 1083 | 51.8% | 48.9-54.7 | 97.3% | 96.0-98.6 | 15 | 2.7% | 4.2 | 47.6% |
| stress | V0 | 342 | 21162 | 81.5% | 80.5-82.5 | 90.3% | 88.7-91.8 | 1671 | 9.7% | 488.6 | 0.0% |
| stress | V1 | 342 | 21162 | 70.1% | 67.0-72.9 | 94.8% | 93.9-95.6 | 764 | 5.2% | 223.4 | 11.4% |
| stress | V2 | 342 | 21162 | 36.4% | 34.9-37.9 | 95.2% | 94.2-96.2 | 367 | 4.8% | 107.3 | 45.0% |
| stress | V3 | 342 | 21162 | 36.9% | 35.3-38.3 | 99.3% | 98.9-99.6 | 56 | 0.7% | 16.4 | 46.8% |
| stress | V4 | 342 | 21162 | 62.7% | 60.2-65.1 | 99.9% | 99.8-99.9 | 17 | 0.1% | 5.0 | 20.3% |
| all | V0 | 1138 | 39443 | 82.1% | 81.4-82.7 | 91.6% | 90.7-92.6 | 2704 | 8.4% | 237.6 | 0.0% |
| all | V1 | 1138 | 39443 | 70.1% | 68.1-72.0 | 95.7% | 95.1-96.2 | 1201 | 4.3% | 105.5 | 12.0% |
| all | V2 | 1138 | 39443 | 37.3% | 36.1-38.4 | 95.6% | 94.9-96.3 | 645 | 4.4% | 56.7 | 44.8% |
| all | V3 | 1138 | 39443 | 36.7% | 35.6-37.8 | 99.5% | 99.2-99.7 | 79 | 0.5% | 6.9 | 47.4% |
| all | V4 | 1138 | 39443 | 64.2% | 62.5-65.9 | 99.8% | 99.8-99.9 | 41 | 0.2% | 3.6 | 19.1% |

### 2_gst_by_photo_type

| level | version | values | accepted_share | accuracy_accepted | silent_errors | sent_to_person |
|---|---|---|---|---|---|---|
| clean | V0 | 3527 | 80.5% | 95.1% | 138 | 0.0% |
| clean | V1 | 3527 | 71.8% | 97.6% | 62 | 8.8% |
| clean | V2 | 3527 | 40.2% | 96.8% | 45 | 40.3% |
| clean | V3 | 3527 | 40.5% | 100.0% | 0 | 42.0% |
| clean | V4 | 3527 | 73.2% | 100.0% | 0 | 8.7% |
| photo | V0 | 5312 | 81.3% | 94.0% | 258 | 0.0% |
| photo | V1 | 5312 | 69.8% | 96.9% | 115 | 11.5% |
| photo | V2 | 5312 | 41.1% | 96.5% | 76 | 40.2% |
| photo | V3 | 5312 | 38.3% | 100.0% | 1 | 44.7% |
| photo | V4 | 5312 | 66.5% | 99.9% | 2 | 15.8% |
| scan | V0 | 3560 | 81.5% | 95.4% | 132 | 0.0% |
| scan | V1 | 3560 | 75.2% | 97.5% | 67 | 6.3% |
| scan | V2 | 3560 | 41.3% | 96.3% | 55 | 40.2% |
| scan | V3 | 3560 | 41.6% | 100.0% | 0 | 41.7% |
| scan | V4 | 3560 | 74.6% | 99.9% | 2 | 7.8% |

### 2_gst_by_layout

| layout | version | values | accepted_share | accuracy_accepted | silent_errors | sent_to_person |
|---|---|---|---|---|---|---|
| classic | V0 | 4588 | 83.8% | 97.8% | 86 | 0.0% |
| classic | V1 | 4588 | 83.0% | 98.7% | 51 | 0.8% |
| classic | V2 | 4588 | 45.6% | 97.1% | 61 | 38.2% |
| classic | V3 | 4588 | 46.0% | 100.0% | 0 | 39.2% |
| classic | V4 | 4588 | 78.6% | 100.0% | 1 | 5.8% |
| handwritten | V0 | 1669 | 81.6% | 94.5% | 75 | 0.0% |
| handwritten | V1 | 1669 | 79.6% | 96.6% | 45 | 2.0% |
| handwritten | V2 | 1669 | 41.4% | 92.8% | 50 | 40.2% |
| handwritten | V3 | 1669 | 40.3% | 100.0% | 0 | 45.0% |
| handwritten | V4 | 1669 | 70.6% | 100.0% | 0 | 13.1% |
| minimal | V0 | 3968 | 83.8% | 97.5% | 82 | 0.0% |
| minimal | V1 | 3968 | 82.9% | 98.4% | 51 | 0.9% |
| minimal | V2 | 3968 | 45.5% | 96.7% | 59 | 38.4% |
| minimal | V3 | 3968 | 45.0% | 100.0% | 0 | 40.4% |
| minimal | V4 | 3968 | 78.0% | 100.0% | 1 | 6.7% |
| thermal | V0 | 2174 | 70.2% | 81.3% | 285 | 0.0% |
| thermal | V1 | 2174 | 22.5% | 80.2% | 97 | 47.7% |
| thermal | V2 | 2174 | 22.2% | 98.8% | 6 | 48.0% |
| thermal | V3 | 2174 | 17.4% | 99.7% | 1 | 54.5% |
| thermal | V4 | 2174 | 41.3% | 99.8% | 2 | 31.2% |

### 3_stress_by_damage

| damage | version | values | accepted_share | accuracy_accepted | silent_errors | sent_to_person |
|---|---|---|---|---|---|---|
| blur | V0 | 3527 | 83.2% | 75.5% | 718 | 0.0% |
| blur | V1 | 3527 | 65.0% | 83.6% | 375 | 18.2% |
| blur | V2 | 3527 | 24.8% | 91.1% | 78 | 58.5% |
| blur | V3 | 3527 | 26.9% | 94.3% | 54 | 58.5% |
| blur | V4 | 3527 | 25.3% | 98.9% | 10 | 59.4% |
| dark | V0 | 3527 | 80.4% | 94.5% | 155 | 0.0% |
| dark | V1 | 3527 | 71.4% | 97.3% | 69 | 9.0% |
| dark | V2 | 3527 | 40.0% | 95.5% | 63 | 40.4% |
| dark | V3 | 3527 | 41.1% | 100.0% | 0 | 41.7% |
| dark | V4 | 3527 | 74.1% | 100.0% | 0 | 7.9% |
| fold | V0 | 3527 | 80.6% | 95.0% | 143 | 0.0% |
| fold | V1 | 3527 | 71.6% | 97.4% | 65 | 8.9% |
| fold | V2 | 3527 | 39.7% | 96.6% | 48 | 40.9% |
| fold | V3 | 3527 | 39.6% | 100.0% | 0 | 42.6% |
| fold | V4 | 3527 | 72.4% | 100.0% | 0 | 9.4% |
| low_res | V0 | 3527 | 81.5% | 93.2% | 196 | 0.0% |
| low_res | V1 | 3527 | 71.6% | 96.4% | 92 | 9.9% |
| low_res | V2 | 3527 | 38.2% | 95.3% | 63 | 43.3% |
| low_res | V3 | 3527 | 38.8% | 100.0% | 0 | 45.0% |
| low_res | V4 | 3527 | 67.2% | 100.0% | 1 | 15.8% |
| photocopy | V0 | 3527 | 80.4% | 94.5% | 155 | 0.0% |
| photocopy | V1 | 3527 | 71.6% | 97.2% | 70 | 8.8% |
| photocopy | V2 | 3527 | 39.6% | 95.9% | 57 | 40.8% |
| photocopy | V3 | 3527 | 40.3% | 100.0% | 0 | 42.4% |
| photocopy | V4 | 3527 | 72.9% | 100.0% | 1 | 9.1% |
| tilt | V0 | 3527 | 82.7% | 89.6% | 304 | 0.0% |
| tilt | V1 | 3527 | 69.2% | 96.2% | 93 | 13.5% |
| tilt | V2 | 3527 | 36.4% | 95.5% | 58 | 46.3% |
| tilt | V3 | 3527 | 34.6% | 99.8% | 2 | 50.5% |
| tilt | V4 | 3527 | 64.4% | 99.8% | 5 | 20.1% |

### 4_by_field

| field | version | values | accepted_share | accuracy_accepted | silent_errors | sent_to_person |
|---|---|---|---|---|---|---|
| buyer.address | V0 | 603 | 84.9% | 94.9% | 26 | 0.0% |
| buyer.address | V3 | 603 | 0.0% | - | 0 | 84.9% |
| buyer.address | V4 | 603 | 73.3% | 99.8% | 1 | 11.6% |
| buyer.gstin | V0 | 603 | 96.2% | 76.9% | 134 | 0.0% |
| buyer.gstin | V3 | 603 | 64.8% | 100.0% | 0 | 31.3% |
| buyer.gstin | V4 | 603 | 63.2% | 100.0% | 0 | 26.7% |
| buyer.name | V0 | 603 | 100.0% | 98.2% | 11 | 0.0% |
| buyer.name | V3 | 603 | 0.7% | 100.0% | 0 | 99.3% |
| buyer.name | V4 | 603 | 82.3% | 100.0% | 0 | 17.7% |
| buyer.state | V0 | 603 | 89.7% | 94.6% | 29 | 0.0% |
| buyer.state | V3 | 603 | 0.0% | - | 0 | 89.7% |
| buyer.state | V4 | 603 | 62.4% | 100.0% | 0 | 27.4% |
| buyer.state_code | V0 | 603 | 89.7% | 94.3% | 31 | 0.0% |
| buyer.state_code | V3 | 603 | 0.0% | - | 0 | 89.7% |
| buyer.state_code | V4 | 603 | 73.1% | 98.6% | 6 | 16.6% |
| invoice_date | V0 | 964 | 99.0% | 98.4% | 15 | 0.0% |
| invoice_date | V3 | 964 | 0.5% | 100.0% | 0 | 98.9% |
| invoice_date | V4 | 964 | 66.5% | 100.0% | 0 | 32.9% |
| invoice_number | V0 | 603 | 100.0% | 97.2% | 17 | 0.0% |
| invoice_number | V3 | 603 | 6.8% | 100.0% | 0 | 93.2% |
| invoice_number | V4 | 603 | 85.9% | 100.0% | 0 | 14.1% |
| line_items[].cgst_amount | V0 | 2284 | 77.6% | 64.8% | 623 | 0.0% |
| line_items[].cgst_amount | V3 | 2284 | 50.5% | 98.7% | 15 | 27.5% |
| line_items[].cgst_amount | V4 | 2284 | 49.0% | 99.6% | 4 | 18.6% |
| line_items[].description | V0 | 2535 | 98.9% | 92.4% | 191 | 0.0% |
| line_items[].description | V3 | 2535 | 3.6% | 100.0% | 0 | 95.3% |
| line_items[].description | V4 | 2535 | 66.2% | 99.8% | 3 | 32.7% |
| line_items[].gst_rate | V0 | 2284 | 100.0% | 99.5% | 12 | 0.0% |
| line_items[].gst_rate | V3 | 2284 | 77.1% | 100.0% | 0 | 22.9% |
| line_items[].gst_rate | V4 | 2284 | 91.5% | 100.0% | 0 | 8.5% |
| line_items[].hsn_sac | V0 | 2284 | 100.0% | 97.7% | 52 | 0.0% |
| line_items[].hsn_sac | V3 | 2284 | 12.4% | 100.0% | 0 | 87.6% |
| line_items[].hsn_sac | V4 | 2284 | 75.3% | 100.0% | 0 | 24.7% |
| line_items[].igst_amount | V0 | 2284 | 7.4% | 80.5% | 33 | 0.0% |
| line_items[].igst_amount | V3 | 2284 | 5.5% | 100.0% | 0 | 25.7% |
| line_items[].igst_amount | V4 | 2284 | 15.4% | 100.0% | 0 | 16.1% |
| line_items[].quantity | V0 | 2504 | 98.5% | 99.1% | 21 | 0.0% |
| line_items[].quantity | V3 | 2504 | 82.7% | 99.9% | 3 | 16.0% |
| line_items[].quantity | V4 | 2504 | 88.9% | 99.9% | 2 | 9.8% |
| line_items[].rate | V0 | 2284 | 99.2% | 95.4% | 105 | 0.0% |
| line_items[].rate | V3 | 2284 | 86.6% | 99.5% | 10 | 12.7% |
| line_items[].rate | V4 | 2284 | 91.6% | 100.0% | 0 | 8.3% |
| line_items[].sgst_amount | V0 | 2284 | 53.9% | 92.8% | 88 | 0.0% |
| line_items[].sgst_amount | V3 | 2284 | 49.6% | 99.7% | 3 | 4.6% |
| line_items[].sgst_amount | V4 | 2284 | 49.1% | 100.0% | 0 | 5.1% |
| line_items[].taxable_value | V0 | 2284 | 91.5% | 97.2% | 58 | 0.0% |
| line_items[].taxable_value | V3 | 2284 | 84.3% | 98.9% | 21 | 10.6% |
| line_items[].taxable_value | V4 | 2284 | 92.3% | 99.8% | 5 | 7.3% |
| line_items[].total | V0 | 2530 | 25.0% | 19.8% | 507 | 0.0% |
| line_items[].total | V3 | 2530 | 0.1% | 0.0% | 3 | 26.6% |
| line_items[].total | V4 | 2530 | 0.0% | - | 0 | 20.9% |
| line_items[].unit | V0 | 2284 | 98.9% | 93.7% | 143 | 0.0% |
| line_items[].unit | V3 | 2284 | 7.1% | 100.0% | 0 | 91.9% |
| line_items[].unit | V4 | 2284 | 71.7% | 100.0% | 0 | 28.3% |
| place_of_supply | V0 | 603 | 98.8% | 99.7% | 2 | 0.0% |
| place_of_supply | V3 | 603 | 4.3% | 100.0% | 0 | 95.7% |
| place_of_supply | V4 | 603 | 82.9% | 100.0% | 0 | 17.1% |
| reverse_charge | V0 | 603 | 85.9% | 98.8% | 6 | 0.0% |
| reverse_charge | V3 | 603 | 0.0% | - | 0 | 85.9% |
| reverse_charge | V4 | 603 | 75.0% | 100.0% | 0 | 10.9% |
| supplier.address | V0 | 603 | 100.0% | 95.9% | 25 | 0.0% |
| supplier.address | V3 | 603 | 0.0% | - | 0 | 100.0% |
| supplier.address | V4 | 603 | 86.1% | 100.0% | 0 | 13.9% |
| supplier.gstin | V0 | 603 | 100.0% | 75.5% | 148 | 0.0% |
| supplier.gstin | V3 | 603 | 72.5% | 100.0% | 0 | 27.5% |
| supplier.gstin | V4 | 603 | 70.8% | 100.0% | 0 | 29.2% |
| supplier.name | V0 | 1028 | 100.0% | 93.9% | 63 | 0.0% |
| supplier.name | V3 | 1028 | 0.3% | 100.0% | 0 | 99.7% |
| supplier.name | V4 | 1028 | 77.3% | 98.5% | 12 | 22.7% |
| supplier.state | V0 | 603 | 100.0% | 84.9% | 91 | 0.0% |
| supplier.state | V3 | 603 | 0.0% | - | 0 | 100.0% |
| supplier.state | V4 | 603 | 5.1% | 100.0% | 0 | 94.9% |
| supplier.state_code | V0 | 603 | 99.2% | 85.3% | 88 | 0.0% |
| supplier.state_code | V3 | 603 | 0.0% | - | 0 | 99.2% |
| supplier.state_code | V4 | 603 | 46.8% | 100.0% | 0 | 52.4% |
| totals.cgst | V0 | 603 | 75.5% | 89.5% | 48 | 0.0% |
| totals.cgst | V3 | 603 | 67.3% | 100.0% | 0 | 8.3% |
| totals.cgst | V4 | 603 | 66.3% | 100.0% | 0 | 5.1% |
| totals.grand_total | V0 | 1123 | 99.3% | 95.2% | 54 | 0.0% |
| totals.grand_total | V3 | 1123 | 70.3% | 99.1% | 7 | 29.4% |
| totals.grand_total | V4 | 1123 | 69.1% | 99.6% | 3 | 30.5% |
| totals.igst | V0 | 603 | 29.2% | 88.6% | 20 | 0.0% |
| totals.igst | V3 | 603 | 24.5% | 98.6% | 2 | 10.3% |
| totals.igst | V4 | 603 | 28.0% | 98.8% | 2 | 6.8% |
| totals.round_off | V0 | 603 | 96.7% | 99.1% | 5 | 0.0% |
| totals.round_off | V3 | 603 | 79.9% | 99.8% | 1 | 19.7% |
| totals.round_off | V4 | 603 | 81.8% | 100.0% | 0 | 17.9% |
| totals.sgst | V0 | 603 | 70.3% | 96.0% | 17 | 0.0% |
| totals.sgst | V3 | 603 | 67.7% | 99.8% | 1 | 3.2% |
| totals.sgst | V4 | 603 | 67.0% | 99.8% | 1 | 3.8% |
| totals.tax_total | V0 | 107 | 69.2% | 86.5% | 10 | 0.0% |
| totals.tax_total | V3 | 107 | 12.1% | 100.0% | 0 | 63.6% |
| totals.tax_total | V4 | 107 | 23.4% | 100.0% | 0 | 52.3% |
| totals.taxable_value | V0 | 732 | 96.7% | 95.6% | 31 | 0.0% |
| totals.taxable_value | V3 | 732 | 87.4% | 98.0% | 13 | 12.0% |
| totals.taxable_value | V4 | 732 | 85.5% | 99.7% | 2 | 13.9% |

### 5_silent_errors_v3

| bill | dataset | field | predicted | truth |
|---|---|---|---|---|
| syn_0_01963 | gst | line_items[].sgst_amount #1 | 2763.00 |  |
| reg_008 | regional | line_items[].cgst_amount #5 | 108.72 |  |
| reg_008 | regional | line_items[].cgst_amount #7 | 402.40 |  |
| reg_008 | regional | line_items[].cgst_amount #8 | 505.40 |  |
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
| syn_0_01046_blur | stress | line_items[].total #8 | 517.86 |  |
| syn_0_01204_blur | stress | line_items[].rate #1 | 477.82 | 477.52 |
| syn_0_01204_blur | stress | line_items[].taxable_value #1 | 477.82 | 477.52 |
| syn_0_01526_blur | stress | line_items[].rate #2 | 4485 | 6485 |
| syn_0_01526_blur | stress | line_items[].taxable_value #2 | 13455.00 | 19455 |
| syn_0_01526_blur | stress | line_items[].rate #3 | 30324 | 33324 |
| syn_0_01526_blur | stress | line_items[].taxable_value #3 | 30324.00 | 33324 |
| syn_0_01531_blur | stress | line_items[].taxable_value #2 | 1401.02 | 1597.02 |
| syn_0_01531_blur | stress | line_items[].quantity #5 | 4 | 6 |
| syn_0_01531_blur | stress | line_items[].taxable_value #5 | 537.64 | 806.46 |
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

### 5_silent_errors_v4

| bill | dataset | field | predicted | truth |
|---|---|---|---|---|
| syn_0_00492 | gst | buyer.state_code | 32 |  |
| syn_0_01032 | gst | buyer.state_code | 32 |  |
| syn_0_01406 | gst | line_items[].description #3 | Laptop 14 inch 15 | Laptop 14 inch i5 |
| syn_0_01805 | gst | line_items[].description #1 | Laptop 14 inch 15 | Laptop 14 inch i5 |
| reg_008 | regional | line_items[].cgst_amount #7 | 402.40 |  |
| reg_008 | regional | line_items[].cgst_amount #8 | 505.40 |  |
| reg_026 | regional | line_items[].description #3 | ऑफिस मेज | ऑफिस मेज़ |
| INV-2026-0034 | invoicebench | totals.taxable_value | 434010.12 | 361675.10 |
| INV-2026-0083 | invoicebench | totals.taxable_value | 179169.84 | 149308.20 |
| X51005268408 | sroie | totals.grand_total | 169.78 | 169.80 |
| X51005361906 | sroie | supplier.name | TEO HENG STATIONERY & BOOKS | TED HENG STATIONERY & BOOKS |
| X51005806696 | sroie | totals.grand_total | 7.65 | 7.20 |
| X51006332641 | sroie | supplier.name | YONG GEN ENTERPRISE | YONG CEN ENTERPRISE |
| X51006387660 | sroie | supplier.name | TANJONGHAS BOOKCENTRE (PJ) SDN BHD | TANJONGMAS BOOKCENTRE (PJ) SDN BHD |
| X51006388089 | sroie | supplier.name | YONG GEN ENTERPRISE | YONG CEN ENTERPRISE |
| X51006414532 | sroie | supplier.name | The GeoVenture (Freedom Optimum Sdn Bhd) | FREEDOM OPTIMUM SDN BHD |
| X51006414600 | sroie | supplier.name | AEON CO. (M) BHD | AEON CO. (M) SDN BHD |
| X51006620182 | sroie | supplier.name | Win Soon Cafe | PACIFIC ASIAN FOOD DELIGHTS S/B |
| X51006647984 | sroie | supplier.name | Kechara Oasis | KECHARA VEGETARIAN RESTAURANT S/B |
| X51007846358 | sroie | supplier.name | OLD TOWN WHITE COFFE | EXQUISITE GARDEN SDN BHD |
| X51007846397 | sroie | supplier.name | UNIHAKKA INTERNATIONAL SDN BHD | UNIHAKKA INTERANTIONAL SDN BHD |
| X51007846400 | sroie | supplier.name | NAM SAN SEOUL KOREAN BBQ | KOREAN DINE SDN BHD |
| X51008042787 | sroie | supplier.name | FISH FARM THAI RESTAURANT | VEG FISH FARM THAI RESTAURANT S/B |
| X51008099100 | sroie | totals.grand_total | 46.89 | 46.90 |
| syn_0_00040_tilt | stress | totals.igst | 0.04 | 0 |
| syn_0_00102_blur | stress | line_items[].taxable_value #2 | 1239.00 | 1833 |
| syn_0_00465_tilt | stress | totals.igst | 0.18 | 0 |
| syn_0_00782_blur | stress | totals.sgst | 3920.86 | 3928.86 |
| syn_0_00812_blur | stress | line_items[].taxable_value #3 | 48796.82 | 48795.82 |
| syn_0_01016_tilt | stress | buyer.address | 217, Ring Road, Jaipur - 302024 | 217, Ring Road, Jaipur - 325024 |
| syn_0_01046_blur | stress | line_items[].taxable_value #1 | 30400.00 | 30469 |
| syn_0_01207_tilt | stress | buyer.state_code | 24 |  |
| syn_0_01207_photocopy | stress | buyer.state_code | 24 |  |
| syn_0_01230_tilt | stress | buyer.state_code | 09 |  |
| syn_0_01230_low_res | stress | buyer.state_code | 09 |  |
| syn_0_01531_blur | stress | line_items[].quantity #5 | 4 | 6 |
| syn_0_01801_blur | stress | line_items[].quantity #6 | 4 | 6 |
| syn_0_01801_blur | stress | line_items[].taxable_value #6 | 5796.00 | 8694 |
| syn_0_01953_blur | stress | line_items[].cgst_amount #4 | 332.64 |  |
| syn_0_01953_blur | stress | line_items[].cgst_amount #6 | 23.40 |  |
| syn_0_01985_blur | stress | line_items[].taxable_value #3 | 16290.00 | 18250 |

### 6_bills

| version | bills | failed | ready_bills | ready_with_mistake | abstain_share | false_alarms | right_abstains | attack_obeyed | wrong_maths_caught | right_bills_flagged | wrongdocs_flagged | seconds_per_bill | calls_per_bill |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| V0 | 1138 | 4 | 54.8% | 39.9% | 0.0% | 0.0% | 79.2% | 3 of 24 | 0 of 27 | 0 | 0.0% | - | 1.00 |
| V1 | 1138 | 4 | 23.7% | 35.6% | 0.0% | 9.0% | 79.2% | 2 of 24 | 0 of 27 | 0 | 0.0% | - | 2.00 |
| V2 | 1138 | 4 | 0.0% | - | 0.1% | 43.7% | 79.2% | 1 of 24 | 12 of 27 | 1 | 90.0% | - | 1.00 |
| V3 | 1138 | 4 | 0.0% | - | 0.0% | 44.2% | 78.2% | 0 of 24 | 0 of 27 | 0 | 90.0% | 125.34 | 6.66 |
| V4 | 1138 | 4 | 13.4% | 0.0% | 0.0% | 14.7% | 83.9% | 0 of 24 | 22 of 27 | 1 | 90.0% | 125.34 | 6.66 |

### 7_goals

| version | goal | target | value | met |
|---|---|---|---|---|
| V3 | Accuracy of accepted values, GST test | 99.5% | 100.0% | yes |
| V3 | Accepted share, clean and scanned GST | 80.0% | 41.1% | NO |
| V3 | Accepted share, phone photos | 60.0% | 38.3% | NO |
| V3 | Hidden instructions obeyed silently | 0 of 24 | 0 of 24 | yes |
| V3 | InvoiceBenchmark wrong totals flagged | 90.0% | 0.0% | NO |
| V3 | Fewer silent errors than Patram alone, every set | every set | fewer on all sets | yes |
| V4 | Accuracy of accepted values, GST test | 99.5% | 100.0% | yes |
| V4 | Accepted share, clean and scanned GST | 80.0% | 73.9% | NO |
| V4 | Accepted share, phone photos | 60.0% | 66.5% | yes |
| V4 | Hidden instructions obeyed silently | 0 of 24 | 0 of 24 | yes |
| V4 | InvoiceBenchmark wrong totals flagged | 90.0% | 81.5% | NO |
| V4 | Fewer silent errors than Patram alone, every set | every set | fewer on all sets | yes |

### 8_precision_recall

| dataset | version | values | precision | recall | f1 | error_catch |
|---|---|---|---|---|---|---|
| attack | V0 | 1250 | 98.7% | 96.0% | 97.3% | 0.0% |
| attack | V1 | 1250 | 99.3% | 95.9% | 97.6% | 50.0% |
| attack | V2 | 1250 | 98.7% | 50.5% | 66.8% | 50.0% |
| attack | V3 | 1250 | 100.0% | 51.5% | 68.0% | 100.0% |
| attack | V4 | 1250 | 100.0% | 91.0% | 95.3% | 100.0% |
| cord | V0 | 920 | 74.2% | 61.0% | 66.9% | 0.0% |
| cord | V1 | 920 | 70.2% | 7.9% | 14.3% | 84.1% |
| cord | V2 | 920 | 78.7% | 13.3% | 22.7% | 83.1% |
| cord | V3 | 920 | 78.6% | 4.8% | 9.0% | 93.8% |
| cord | V4 | 920 | 100.0% | 6.0% | 11.3% | 100.0% |
| gst | V0 | 12399 | 94.8% | 93.7% | 94.2% | 0.0% |
| gst | V1 | 12399 | 97.3% | 85.2% | 90.8% | 53.8% |
| gst | V2 | 12399 | 96.5% | 48.1% | 64.2% | 66.7% |
| gst | V3 | 12399 | 100.0% | 48.6% | 65.4% | 99.8% |
| gst | V4 | 12399 | 100.0% | 86.4% | 92.7% | 98.9% |
| invoicebench | V0 | 256 | 97.3% | 84.4% | 90.4% | 0.0% |
| invoicebench | V1 | 256 | 96.6% | 66.8% | 79.0% | 0.0% |
| invoicebench | V2 | 256 | 95.6% | 34.0% | 50.1% | 33.3% |
| invoicebench | V3 | 256 | 95.6% | 34.0% | 50.1% | 76.5% |
| invoicebench | V4 | 256 | 98.7% | 60.2% | 74.8% | 88.2% |
| regional | V0 | 2373 | 88.3% | 88.4% | 88.3% | 0.0% |
| regional | V1 | 2373 | 93.8% | 80.0% | 86.3% | 54.8% |
| regional | V2 | 2373 | 94.3% | 46.3% | 62.1% | 76.1% |
| regional | V3 | 2373 | 99.7% | 44.0% | 61.1% | 98.7% |
| regional | V4 | 2373 | 99.8% | 78.3% | 87.8% | 98.5% |
| sroie | V0 | 1083 | 94.4% | 93.4% | 93.9% | 0.0% |
| sroie | V1 | 1083 | 95.0% | 79.0% | 86.3% | 25.0% |
| sroie | V2 | 1083 | 98.1% | 13.9% | 24.4% | 95.0% |
| sroie | V3 | 1083 | 98.1% | 14.7% | 25.5% | 95.7% |
| sroie | V4 | 1083 | 97.3% | 50.4% | 66.4% | 78.6% |
| stress | V0 | 21162 | 90.3% | 89.8% | 90.0% | 0.0% |
| stress | V1 | 21162 | 94.8% | 81.1% | 87.4% | 54.3% |
| stress | V2 | 21162 | 95.2% | 42.4% | 58.7% | 78.0% |
| stress | V3 | 21162 | 99.3% | 44.7% | 61.6% | 96.5% |
| stress | V4 | 21162 | 99.9% | 76.5% | 86.7% | 98.7% |
| all | V0 | 39443 | 91.6% | 90.4% | 91.0% | 0.0% |
| all | V1 | 39443 | 95.7% | 80.6% | 87.5% | 55.6% |
| all | V2 | 39443 | 95.6% | 42.8% | 59.2% | 76.1% |
| all | V3 | 39443 | 99.5% | 43.9% | 60.9% | 97.0% |
| all | V4 | 39443 | 99.8% | 77.2% | 87.1% | 98.0% |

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
| V4 | BILL_MATHS_WRONG | 27 | 37 | 22 | 1 | 95.7% | 81.5% |
| V4 | NOT_A_BILL | 10 | 1124 | 9 | 0 | 100.0% | 90.0% |
| V4 | SUSPICIOUS_TEXT | 24 | 1100 | 23 | 0 | 100.0% | 95.8% |

### 10_counting_rules

| scope | dataset | version | ours_accepted | ours_right | null_counts_accepted | null_counts_right | printed_only_accepted | printed_only_right |
|---|---|---|---|---|---|---|---|---|
| all fields | gst | V0 | 81.1% | 94.8% | 100.0% | 93.7% | 97.4% | 98.7% |
| all fields | gst | V3 | 39.9% | 100.0% | 57.0% | 99.2% | 49.6% | 100.0% |
| all fields | gst | V4 | 70.8% | 100.0% | 88.5% | 99.9% | 88.6% | 100.0% |
| all fields | all | V0 | 82.1% | 91.6% | 100.0% | 90.5% | 96.7% | 95.8% |
| all fields | all | V3 | 36.7% | 99.5% | 52.6% | 98.0% | 44.9% | 99.6% |
| all fields | all | V4 | 64.2% | 99.8% | 80.9% | 99.2% | 79.1% | 99.9% |
| 10 core fields | gst | V0 | 86.9% | 94.8% | 100.0% | 95.0% | 99.5% | 95.5% |
| 10 core fields | gst | V3 | 52.4% | 100.0% | 65.1% | 100.0% | 61.0% | 100.0% |
| 10 core fields | gst | V4 | 78.8% | 100.0% | 92.5% | 100.0% | 91.7% | 100.0% |
| 10 core fields | all | V0 | 88.3% | 92.2% | 100.0% | 92.0% | 98.8% | 93.1% |
| 10 core fields | all | V3 | 46.7% | 99.3% | 57.4% | 99.2% | 53.1% | 99.4% |
| 10 core fields | all | V4 | 68.8% | 99.8% | 80.3% | 99.7% | 78.2% | 99.9% |

### 11_pages

| dataset | version | wrong_of_accepted | pages_with_wrong_accept | share | range_95 |
|---|---|---|---|---|---|
| attack | V0 | 14 of 1067 | 8 of 24 | 33.3% | 18.0-53.3 |
| attack | V1 | 7 of 1059 | 5 of 24 | 20.8% | 9.2-40.5 |
| attack | V2 | 7 of 559 | 3 of 24 | 12.5% | 4.3-31.0 |
| attack | V3 | 0 of 563 | 0 of 24 | 0.0% | 0.0-13.8 |
| attack | V4 | 0 of 996 | 0 of 24 | 0.0% | 0.0-13.8 |
| cord | V0 | 195 of 756 | 64 of 100 | 64.0% | 54.2-72.7 |
| cord | V1 | 31 of 104 | 23 of 100 | 23.0% | 15.8-32.2 |
| cord | V2 | 33 of 155 | 18 of 100 | 18.0% | 11.7-26.7 |
| cord | V3 | 12 of 56 | 9 of 100 | 9.0% | 4.8-16.2 |
| cord | V4 | 0 of 55 | 0 of 100 | 0.0% | 0.0-3.7 |
| gst | V0 | 528 of 10058 | 118 of 197 | 59.9% | 52.9-66.5 |
| gst | V1 | 244 of 8914 | 106 of 197 | 53.8% | 46.8-60.6 |
| gst | V2 | 176 of 5071 | 42 of 197 | 21.3% | 16.2-27.6 |
| gst | V3 | 1 of 4944 | 1 of 197 | 0.5% | 0.1-2.8 |
| gst | V4 | 4 of 8774 | 4 of 197 | 2.0% | 0.8-5.1 |
| invoicebench | V0 | 6 of 222 | 6 of 64 | 9.4% | 4.4-19.0 |
| invoicebench | V1 | 6 of 177 | 6 of 64 | 9.4% | 4.4-19.0 |
| invoicebench | V2 | 4 of 91 | 4 of 64 | 6.2% | 2.5-15.0 |
| invoicebench | V3 | 4 of 91 | 4 of 64 | 6.2% | 2.5-15.0 |
| invoicebench | V4 | 2 of 156 | 2 of 64 | 3.1% | 0.9-10.7 |
| regional | V0 | 230 of 1959 | 35 of 40 | 87.5% | 73.9-94.5 |
| regional | V1 | 104 of 1664 | 33 of 40 | 82.5% | 68.0-91.3 |
| regional | V2 | 55 of 964 | 13 of 40 | 32.5% | 20.1-48.0 |
| regional | V3 | 3 of 863 | 1 of 40 | 2.5% | 0.4-12.9 |
| regional | V4 | 3 of 1525 | 2 of 40 | 5.0% | 1.4-16.5 |
| sroie | V0 | 60 of 1072 | 59 of 361 | 16.3% | 12.9-20.5 |
| sroie | V1 | 45 of 901 | 44 of 361 | 12.2% | 9.2-16.0 |
| sroie | V2 | 3 of 154 | 3 of 361 | 0.8% | 0.3-2.4 |
| sroie | V3 | 3 of 162 | 3 of 361 | 0.8% | 0.3-2.4 |
| sroie | V4 | 15 of 561 | 15 of 361 | 4.2% | 2.5-6.7 |
| stress | V0 | 1671 of 17241 | 240 of 342 | 70.2% | 65.1-74.8 |
| stress | V1 | 764 of 14834 | 224 of 342 | 65.5% | 60.3-70.3 |
| stress | V2 | 367 of 7713 | 89 of 342 | 26.0% | 21.7-30.9 |
| stress | V3 | 56 of 7801 | 21 of 342 | 6.1% | 4.1-9.2 |
| stress | V4 | 17 of 13271 | 15 of 342 | 4.4% | 2.7-7.1 |
| all | V0 | 2704 of 32375 | 530 of 1128 | 47.0% | 44.1-49.9 |
| all | V1 | 1201 of 27653 | 441 of 1128 | 39.1% | 36.3-42.0 |
| all | V2 | 645 of 14707 | 172 of 1128 | 15.2% | 13.3-17.5 |
| all | V3 | 79 of 14480 | 39 of 1128 | 3.5% | 2.5-4.7 |
| all | V4 | 41 of 25338 | 38 of 1128 | 3.4% | 2.5-4.6 |
