# Challenge Lab: safe offline research helpers

This optional folder belongs to the **GitHub review branch**. It is independent of the existing Etsy product-file directories and does not edit or publish listings.

The standalone tools complement the separate Mocksy `/challenge` web application without copying its third-party application code. They use only Python's standard library and do not connect to Etsy, GitHub, model APIs, or payment systems.

## Commands

```bash
# Run 11 local quality and budget tests, no internet required.
python3 -m unittest discover -s challenge-lab-tools -v

# Extract title and numeric price fields from your existing CSV to a <2MB file.
python3 challenge-lab-tools/etsy_lab.py prepare-csv source.csv clean.csv --max-rows 1000

# Evaluate a dated, manually exported Challenge Lab v1 JSON snapshot.
python3 challenge-lab-tools/etsy_lab.py budget snapshot.json --new-listings 3 --ads 2.00
```

The input snapshot must include `schemaVersion: 1`, `shopName`, `observedAtLabel`, `statsPeriod`, `sourceNote`, `challenge.authorizedCapUSD` (20), and four finance fields: `postedFeesUSD`, `postedMarketingUSD`, `knownChatGPTFeesUSD`, `unassignedFeesUSD`.

- Existing posted fees and marketing are counted **once**. Known and unassigned fees must reconcile to the posted-fee total.
- Planned costs are **additional**; they never reset or increase the user's $20 budget, even if revenue is earned.
- All figures are *historical manually imported snapshots*. Before new spending, reconcile the live Etsy payment account.
- The CSV converter removes all columns other than titles/prices, preserves quoted text and escaped quotes, and prefixes formula-looking titles to reduce spreadsheet injection risk. CSV exports are **historical competitor examples**, not verified current keyword demand, Etsy ranking or sales.
- Do **not** commit shop credentials, customer details, real private Stats exports or payment records to this public repository.
- These scripts do not deploy Mocksy, perform Etsy OAuth, submit drafts or change the storefront.

The parent repository is a public storage location for product listing photos and downloadable files. Changes in this folder should be reviewed separately and should not affect any other agent's product work.
