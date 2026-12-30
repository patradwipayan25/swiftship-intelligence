#SwiftShip Logistics — Customer Handover

Prepared by: Dwipayan Patra
Date: 31 December 2026

 ## 1. Executive Summary

SwiftShip Logistics faces financial losses because its ERP, tracking and billing systems operate independently making it difficult to identify discrepancies between them.The developed system integrates these three data sources using Python, SQLite and Streamlit. After analysing 387 input records, the system identified 35 exceptions with a total potential financial exposure of $3,720.50. The major contributors were billing overcharges of $1,610 and estimated SLA penalties of $1,595.The dashboard enables the operations team to detect errors, prioritize investigations and improve operational visibility which is helping management make more informed decisions.


## 2. Financial Findings

Billing overcharges: 13 cases were identified, representing a financial exposure of $1,610. These occurred due to incorrect charges, duplicate billing and invoices for cancelled shipments.

SLA breaches: 15 cases were identified, representing an estimated financial exposure of $1,595. These occurred when shipments missed their promised delivery deadlines.

Orphan records and conflicts: 3 cases were identified, representing an exposure of $415.50 due to unmatched orders or contradictory information across systems.

Stalled shipments: 4 cases were identified, representing an estimated exposure of $100. These involved undelivered shipments without tracking updates for more than 48 hours.

The total potential financial exposure identified from the synthetic dataset is $3,720.50.


## 3. Priority Recommendations


1.Billing Accuracy: The Finance team should verify incorrect and duplicate invoices before approving payments to prevent unnecessary financial losses.

2.SLA Performance: The Operations team should regularly check delivery deadlines and coordinate with carriers to reduce shipment delays.

3.Data Consistency: The IT team should investigate unmatched records and correct contradictory information across systems to improve data and operational efficiency.

## 4. 30-Day Implementation Plan


On day 1, the finance and operations teams should review the exceptions, investigate billing discrepancies and prioritize delayed shipments. During the first week, responsibilities should be assigned to the respective team along with building a daily monitoring process.In the second week, the IT and finance teams should obtain authorized access to the existing systems and validate the financial assumptions. During the third week, the engineering and operations teams should test the solution using real operational data and resolve any integration issues.By the fourth week, management and finance should evaluate overall performance, assess actual financial recovery and identify further opportunities for operational improvement.

## 5. Operational Runbook
 ### Carrier Tracking Feed Failure

In case of a tracking feed failure, the Operations team should first investigate the error and check the last successful tracking update. The issue should then be reported to the respective carrier and IT team. Once the missing records are obtained, they should be reprocessed without creating duplicate entries. The issue should be considered resolved when tracking updates are restored and missing records are successfully reconciled.
Quarantined Records

If quarantined records increase, the IT team should review the existing invalid records and their rejection reasons to identify the source of incorrect information. The responsible department should provide corrected data while the original records are preserved for reference. After reprocessing, the team should verify that the corrected records have been successfully accepted. Conflicting records should be escalated to Engineering for further review.


## 6. Key Performance Indicators

The operations team should reduce the SLA breach rate from 24.6% to below 10% and stalled shipments from four to lesser than two. The finance team should focus on reducing billing overcharges from 13 cases to lesser than three while the IT team should aim to resolve all outstanding quarantined records. Financial recovery should be assessed weekly by the finance team. These proposed targets should be checked regularly over the next 30 days and validated using actual operational data.

## 7. Limitations and Next Steps

The current project operates on synthetic data and the SLA penalties, currency conversion rates and operational costs are based on demonstration assumptions. Therefore, the calculated amount of $3,720.50 represents potential financial exposure rather than confirmed losses. Future improvements require integration with SwiftShip's actual ERP, tracking and billing systems. Financial recovery and operational improvements should be evaluated and verified using actual company data.