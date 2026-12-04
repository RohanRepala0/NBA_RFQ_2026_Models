# Co-Invest search_prediction_markets calls, Dec 4 2026 (raw responses)

## 1. ~19:42Z  {"category":"sports","query":"NBA","limit":25}
Returned 10 groups (limit 25 requested): NBA winner 2026/2027 (11492 OKC 0.089705, 11493 SAS 0.24397, 11495 PHI 0.10932; volume_24h 1706677);
54725 DAL vs SAS (DAL 0.255885 / SAS 0.744115; ends_at 2027-03-05T02:30:00+00:00; volume_24h 396595);
54724 ATL vs PHI (0.49132 / 0.50868; ends_at 2027-03-05T00:00:00+00:00; volume_24h 290512);
56987 DEN vs SAC (0.826645 / 0.173355; ends_at 2027-03-07T02:00:00+00:00; volume_24h 175405);
56982 NYK vs WAS (0.76352 / 0.23648; ends_at 2027-03-06T23:00:00+00:00; volume_24h 84205);
56977 DET vs BOS (0.421255 / 0.578745; ends_at 2027-03-06T00:30:00+00:00; volume_24h 57668);
56981 UTA vs MIL (0.52735 / 0.47265; ends_at 2027-03-06T22:00:00+00:00; volume_24h 46993);
56984 MIN vs LAC (0.72212 / 0.27788; ends_at 2027-03-07T00:00:00+00:00; volume_24h 30800);
56978 POR vs MEM (0.647145 / 0.352855; ends_at 2027-03-06T03:00:00+00:00; volume_24h 22691);
56983 CLE vs ORL (0.52357 / 0.47643; ends_at 2027-03-06T23:00:00+00:00; volume_24h 19080).
Not returned: 56980 HOU vs PHX, 56986 OKC vs LAL (both listed in Hyperliquid outcomeMeta with live books).

## 2. ~19:49Z  {"match":"Rockets Suns","category":"sports","limit":25}
No prediction markets matched search="Rockets Suns", category="sports".

## 3. ~19:49Z  {"query":"Houston Rockets","limit":25}
No prediction markets matched search="Houston Rockets".

## 4. ~19:49Z  {"match":"HOU PHX","limit":25}
No prediction markets matched search="HOU PHX".

## 5. ~19:50Z  {"query":"Lakers","limit":25}
Returned 3 groups, all Spanish La Liga (Athletic Club vs Real Madrid 56927-56930; Sevilla FC vs Malaga 56947-56950;
FC Barcelona vs RC Celta 56921-56924), each volume_24h 0. No NBA market.

## 6. ~19:50Z  {"match":"Oklahoma City Thunder vs Los Angeles Lakers","category":"sports","limit":25}
No prediction markets matched search="Oklahoma City Thunder vs Los Angeles Lakers", category="sports".

## 7. ~19:50Z  show_prediction_orderbook {"market_id":"56986","outcome_id":"0","depth":20}
Served normally (see 20261204T195000Z_show_prediction_orderbook_56986_0_d20.txt), with a Liquid app link.

## 8. ~20:12Z  {"query":"NFL","category":"sports","limit":25}
Returned 14 groups (13 NFL games + NFL winner 2027). So there is no 10-group cap; the NBA query in call 1 returned 10 because only 10 NBA groups are in the search index.
volume_24h: 53179 CLE-CIN 1063213; 53189 DEN-MIA 1044777; 53191 NE-BUF 973119; 53181 NYG-SF 891084; 53180 CHI-JAX 834536;
53194 MIN-CAR 748203; NFL winner 2027 (1488 BUF 0.179895) 746303; 53186 NO-GB 660591; 53184 TB-LAC 590059; 53200 SEA-DAL 489047;
53183 ATL-DET 402250; 53187 ARI-PHI 328365; 53196 PIT-HOU 214596; 53185 TEN-WAS 198076.
ends_at again = scheduledStart + 90 days (e.g. 53179 ends_at 2027-03-06T18:00Z, kickoff 2026-12-06T18:00Z).

## 9. ~20:14Z  {"query":"MVP","limit":25}
No prediction markets matched search="MVP".

## 10. ~20:14Z  {"category":"politics","limit":25}
No prediction markets matched category="politics".
