# Changelog

## [0.4.3](https://github.com/dchernykh1984/StravaProtocolGenerator/compare/v0.4.2...v0.4.3) (2027-01-02)


### Bug Fixes

* **login:** the manual Strava login does not wait for a page's last script, which one unanswered tracker held for 30 seconds ([79d3109](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/79d31099f4a4f1114a3eafcc5a0d3e945c8f844c))
* **login:** the manual Strava login ends once Strava takes the session, whether or not it gives a remember-me cookie ([02d051b](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/02d051b491a19cbf280d0fb681ff49c0c09c55dc))
* **strava:** a dropped connection or an answer that does not come from Strava is told as a connection error, like the site's ([3a327ee](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/3a327ee2990e2620cdbfa8a5fde4c9c2e8d3330f))

## [0.4.2](https://github.com/dchernykh1984/StravaProtocolGenerator/compare/v0.4.1...v0.4.2) (2026-12-25)


### Bug Fixes

* **files:** a protocol file or template picked inside the program's folder goes along with a copy of it, so the next event no longer writes over this one's protocols ([8359f9c](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/8359f9c18c0218d9e6838b47989e5d82876e5bcb))
* **site:** a dropped connection or an answer that does not come while publishing is told beside that protocol, it no longer ends the whole run ([e00cb77](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/e00cb7753964f90337452df2940ac3eb434b0006))
* **site:** a list of riders the network cut off, or an answer without it, is told and publishes nothing; the local files are still written ([df4a7ae](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/df4a7ae377b96d1d9cc09b84f82bc70f5a9111ed))
* **site:** a run that did not get the registered riders publishes nothing and says so, it replaced a good protocol with one where nobody was registered ([e107a65](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/e107a653fae6b1727a7371d484407687d0c4e7e5))

## [0.4.1](https://github.com/dchernykh1984/StravaProtocolGenerator/compare/v0.4.0...v0.4.1) (2026-11-07)


### Bug Fixes

* **ci:** restore the macos release asset, lost to a retired runner label ([f9ac1ba](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/f9ac1ba0509b99facde036ef910d6aea7204d7fe))

## [0.4.0](https://github.com/dchernykh1984/StravaProtocolGenerator/compare/v0.3.1...v0.4.0) (2026-11-07)


### Features

* **site:** publish each stage's and the cup's protocols into a protocol section of the event on the site ([8ec3767](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/8ec376707cccfdf4d9269768a74babeddfc6e512))


### Bug Fixes

* **config:** a section number beyond what the site holds reads as the first, so the window still opens ([79df68e](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/79df68e2f686794dec2adcc47f89c8b7f400536f))
* **site:** a delete the site refuses says what the site answered ([c4f2d5c](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/c4f2d5c37836afc17b02cb6c0d0889f0d0bab053))

## [0.3.1](https://github.com/dchernykh1984/StravaProtocolGenerator/compare/v0.3.0...v0.3.1) (2026-10-24)


### Bug Fixes

* **document:** give each kind of column a rank of its own, so only the stages fall out together ([dfe824e](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/dfe824e7ea2f182cc038b275898f816de2a984df))

## [0.3.0](https://github.com/dchernykh1984/StravaProtocolGenerator/compare/v0.2.1...v0.3.0) (2026-10-24)


### Features

* **document:** leave the date, place, course and sponsors to the site's event page ([74be2d5](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/74be2d580812b5490b66ca6bb295193577ba6fc4))
* **document:** rank the columns so a narrow screen leaves out statistics first, as FinishProtocolGenerator does ([8ede67c](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/8ede67c47236741ef0eae609570f17d89a972611))


### Documentation

* **readme:** say what the protocol data leaves to the event page and how its columns are ranked ([769d2bf](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/769d2bff789fab8de715dc53d3c09e13b163a8dc))

## [0.2.1](https://github.com/dchernykh1984/StravaProtocolGenerator/compare/v0.2.0...v0.2.1) (2026-10-24)


### Bug Fixes

* **ui:** read the protocol format back as a ProtocolFormat so Generate saves and runs ([a0cdab1](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/a0cdab1bf8cf5f13976efd43b764e178ecefa57a))

## [0.2.0](https://github.com/dchernykh1984/StravaProtocolGenerator/compare/v0.1.7...v0.2.0) (2026-10-24)


### Features

* **protocols:** send stage and cup protocols to the site as structured data ([35c2a81](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/35c2a8148194ca48cc29d6ec6b8bf9a7123b9208))


### Bug Fixes

* **deps:** patch certifi ([b8c339b](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/b8c339b7ef94b56ffcbbcd8e7a70431ce7685d55))
* **protocols:** keep a group whose name looks like a hashed id apart from the group it imitates ([3d074cd](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/3d074cdae2632da1d09b37d5559faebb98d27efc))
* **protocols:** keep long group names apart with stable ids ([59b33d3](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/59b33d3e4cddc7f0f63c44b15371cb30404add21))
* **protocols:** list a group once when names repeat ([3daacdc](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/3daacdcac5a28bc7e164deeb892aa876afbcde52))
* **protocols:** publish the HTML when the site refuses a data-only upload ([94d7f43](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/94d7f435fac46a2f24531baf3765a7069a41d1ad))


### Documentation

* **protocols:** describe sending protocols as data ([f85be27](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/f85be2759a9c022b9e51898499386779254bdfe2))

## [0.1.7](https://github.com/dchernykh1984/StravaProtocolGenerator/compare/v0.1.6...v0.1.7) (2026-10-16)


### Bug Fixes

* **build:** bundle selenium submodules so the login browser starts ([ec6f715](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/ec6f715ebc7719ca1b5f8096786883809e724d5f))
* resolve relative output and template paths against the app folder ([539c585](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/539c585f3588dfebda9d31c3924ce45ff6f8ef13))

## [0.1.6](https://github.com/dchernykh1984/StravaProtocolGenerator/compare/v0.1.5...v0.1.6) (2026-07-27)


### Bug Fixes

* keep the macos bundle file name free of spaces ([2302859](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/2302859502e23401f6de09c8f4c123317e1d104c))

## [0.1.5](https://github.com/dchernykh1984/StravaProtocolGenerator/compare/v0.1.4...v0.1.5) (2026-07-27)


### Bug Fixes

* give the macos bundle a proper identifier and version ([7dc4f0b](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/7dc4f0b99396ae7cf40e811ccea5849d0520262e))
* show the full app name in the dock and task switcher ([68e8a35](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/68e8a3545074668c5d4d622cce64295e3ae53df6))

## [0.1.4](https://github.com/dchernykh1984/StravaProtocolGenerator/compare/v0.1.3...v0.1.4) (2026-07-25)


### Bug Fixes

* keep uv.lock in step with the released version ([0f5394c](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/0f5394c7976c018d3f5062592aeb13cb48ac57fc))

## [0.1.3](https://github.com/dchernykh1984/StravaProtocolGenerator/compare/v0.1.2...v0.1.3) (2026-07-25)


### Documentation

* explain how to run the app from a release ([e24c57a](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/e24c57aeac2364a8a2d1453e25969e89a282acf7))

## [0.1.2](https://github.com/dchernykh1984/StravaProtocolGenerator/compare/v0.1.1...v0.1.2) (2026-07-22)


### Bug Fixes

* embed the app icon in the macOS build ([b4c4bb1](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/b4c4bb1b2fe07c1319331ab918500d9cfb80d8ab))

## [0.1.1](https://github.com/dchernykh1984/StravaProtocolGenerator/compare/v0.1.0...v0.1.1) (2026-07-21)


### Bug Fixes

* reliable release builds (linux-aarch64 on ubuntu-24.04, drop Intel macOS) ([4f651e5](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/4f651e5a18ecd838c05b0105ff68b3257d119d68))

## 0.1.0 (2026-07-21)


### Features

* add a configurable completed-stages count to the cup total column ([5501430](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/550143006d78c2d64bade3ff1dd9c0e38075ec04))
* add a default date-range mode that auto-selects scrape windows ([bc2a0c8](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/bc2a0c874437e36ab935384ecc638e4551828195))
* add a group column with place-in-group to the absolute protocols ([9333d84](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/9333d8432b28525e0f6075c24b96672edde8bd9e))
* add a local per-segment store that accumulates observed efforts ([7d0d787](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/7d0d78797c4f48ab6d5deb3ce54bf7c6fd037af8))
* add a Strava-orange application icon ([ba37967](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/ba379670223bef02d44f835e712a56c7c9923055))
* add an auto-refresh interval to regenerate on a timer ([dd07679](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/dd076794ff1e03dbc87e2eafa95f7551a559db03))
* add assisted Strava login that captures cookies from a manual sign-in ([341daab](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/341daabcde4ef39da7c3d0d73bf69252fc0e4250))
* add configurable year, team, and city columns from the registration ([20ef1d4](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/20ef1d465e998f4ecef34eb59f0f5661e6c82029))
* add cycling-site API client for roster and protocol publishing ([526108b](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/526108b3bdc028abb01ed7df3dc890e3db971164))
* add leaderboard row and registration participant/category models ([7b42f11](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/7b42f114445b44db94dfab9085fa6d607e6e77d4))
* add per-protocol race info header/footer and gap-to-leader columns ([84fd6e7](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/84fd6e72fcc6790efaf46f734484a2648f1fc504))
* add stage copies to the left or right of the current tab ([1c220d8](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/1c220d8bb5f90c3280037a722c7d2cc73edee8e2))
* add stage, cup, and app configuration with JSON serialization ([fbcccb1](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/fbcccb15d9cf4e855fe8366feee4821b87ae53e4))
* add the PySide6 desktop UI for editing, generating, and publishing ([0d10d45](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/0d10d451f98009ff9ae4f2422131046fb53e8bd2))
* aggregate stage and cup standings with grouping and ranking ([60155fd](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/60155fd42ebf6a67a538a9d61038acdb0dacd3b0))
* build protocols from the segment store instead of a single snapshot ([e822ba1](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/e822ba153e5fd2f9cc5c6c7cd305208f18a598f2))
* center the group heading and add a configurable group-label prefix ([309061a](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/309061ae76085e67c3278c7360a82fa4534a858f))
* clarify the broadcast token publishes to the site URL ([46784d0](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/46784d05fae6a5d3f5d4046f05b247ec0aadcc70))
* cluster equal-result riders by group in the absolute protocol ([564d5d4](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/564d5d4fa01074560cb7a9f9c63a0fbdd0fd071a))
* compact the cup section onto shared rows to shorten the window ([a05fbdb](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/a05fbdb58f1335f29c7845fd10e47a05bf017281))
* confirm before closing the main window ([db63967](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/db63967653c9a5e0f61f1f83884ea426f851e965))
* freeze Strava data per stage to reuse it without re-scraping ([66cdcd1](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/66cdcd1ff113bfbfad301134a7b800c5f9d5dbb2))
* give each segment its own Strava date_range, gender, and filter_type dropdowns ([4171fbf](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/4171fbf7f8d1656812bf1dd0d59c613736c3b976))
* identify duplicate registrations by id in the Strava id warning ([f932141](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/f932141289bdfd42c435e327ecfb87010b22bff7))
* label stage date bounds as inclusive ([2d40216](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/2d402168028c4db0ce14dcc22c6c8cbf47c0fba1))
* lay globals and cup side by side to shorten the window ([a8b06b0](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/a8b06b052970ab4e336a25458820b357dc7bf78f))
* localize Strava-statistics units per language in group protocols ([d5b4847](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/d5b48474a708f7ef2b42fcdde0242b9c279751c8))
* log each Strava leaderboard request to the event log ([b907166](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/b9071660ced4621fe1836a24d3e7a4d0567e447a))
* make the unregistered group per-protocol with a show toggle ([ca915ee](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/ca915eeec624f904eb7c17a7961693845e0cba5f))
* mark no-result riders as DNF with a per-protocol disable toggle ([dd6862c](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/dd6862c4a4868bd82424536b9a67bd4a56d5147a))
* match leaderboard rows to registrations by Strava id then name ([4889d3d](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/4889d3d64105f222c18a37acf80c62f10b7967e1))
* mirror the event log to a file when the checkbox is enabled ([0fad07d](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/0fad07d4cfe84493f6d9d18cca49a9f98fa8a233))
* optional Strava-statistics columns in group protocols ([4e1dcbf](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/4e1dcbf0ffc9040eb86c6f6fdcd7822dc87cc2fb))
* optionally add Strava profile and effort links to protocols ([0080f59](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/0080f599eddb362e3772621bc8ac4a5409db5a83))
* orchestrate roster, scraping, scoring, rendering, and publishing ([7a2a680](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/7a2a680f33a987f2f0fc2206998c18c8b6ae8f05))
* organize the window into Main, Cup, and Stages tabs ([6f54c3d](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/6f54c3dcc0d035c11d7523956a6e726780e0c85a))
* parse Strava leaderboard HTML, build segment URLs, filter by date ([01b07d9](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/01b07d9cedfeafc7ff3bdf53a4b521227392060b))
* parse Strava result times to seconds and format protocol times ([5789e65](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/5789e6582af237d652fb9a4839bfeb0a1fc67436))
* persist config with redacted history and archive raw scraped data ([9e7cb34](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/9e7cb34a00f6438e22d06051064c7fee3dcf9e77))
* persist each segment's store and back up scrapes in a per-segment tree ([89414d3](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/89414d363bc5113dbbe5f39c1054f2f1a12c00ff))
* persist segment stores to disk and offer the default date-range mode ([6ce71ed](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/6ce71edea66ded2f197a87b2f1fbe89f9e4dc1cd))
* persist the log-to-file checkbox state in the config ([28d3fc0](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/28d3fc02b8bd87558b07e305c9a6ce1468d939a3))
* pick protocol output files with a browse dialog ([ad2036e](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/ad2036ec45f0a671a2ea9b685fc805d6262642f1))
* pick stage dates from a calendar instead of typing them ([9a4a651](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/9a4a6516e884850b4b81c2ab691158676a60e523))
* pick the template file with a browse dialog on its field ([205fb3f](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/205fb3fec4360f893d78f1353f05eb7474a72787))
* rank the cup by stages completed, then by the cup total ([dc5177d](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/dc5177def9a92293673520845f6fa76a2ca461bb))
* read leaderboards from Strava's JSON endpoint instead of scraping HTML ([2b92fa7](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/2b92fa72aa80afe34a5bf637688b1eb781b7d758))
* rename the roster token field to Registration list token ([716508b](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/716508b1e121ba71f481e62e2162f7013a52ca1d))
* render stage and cup protocols with FinishProtocolGenerator styling ([94f0417](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/94f0417cf28f10de7bb3f1b4023f476353b91e7f))
* replace the two generate buttons with a single generate action ([cb3e6e0](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/cb3e6e06a54453b34d44c5a22794da7edf558336))
* resolve app data next to the executable for portable builds ([ae035bd](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/ae035bdc8fe28eb725da9c5e44cd957fd255597c))
* resolve strava.app.link registrations to athlete ids with a cached button ([266a6a5](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/266a6a5b723ca104d93273cbad4f48a9f7573a67))
* reuse a saved Strava session over HTTP instead of logging in each run ([be7a8ff](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/be7a8ffbd67b334baf7a2d5e38a535bc4249d271))
* save page HTML and a screenshot on login failure for diagnostics ([678b313](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/678b31384e8fb1fcf68991bf547c2e2c57cf0923))
* scrape segment leaderboards page by page over an abstract browser ([20bd84c](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/20bd84c1cb6b5c86645b9585f7a760e776701c35))
* show Strava statistics on the absolute stage protocol too ([a0f1fa0](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/a0f1fa0fbe5428f84ad03938f9aaa9edce4fe409))
* show the Strava password in plain text for easier debugging ([5c1c99c](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/5c1c99c359d7eb41b4eedb7ccd1a8dbd16eaae09))
* split the stage editor into two columns to shorten the window ([e5e9464](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/e5e94646abc622b0ce3e987463b6a700f2224973))
* warn in the generation log when two registrations share a Strava id ([74eba83](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/74eba834628a47dac43d59c74d975f1591ace8f2))


### Bug Fixes

* align the segment column headers with their fields in one grid ([dea1fea](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/dea1feae5659b89d30e5e3bd13b1a73f43935c46))
* dismiss the Strava cookie banner so the login form is interactable ([1fc7d02](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/1fc7d024c334741a586d583ab00f33b9251eb55b))
* drive Strava's multi-step cookie-gated login with exact selectors ([2362f2b](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/2362f2b18d83c545ec9f8262b626b7b65fadc842))
* fall back to defaults when a config block is null instead of crashing ([24925c8](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/24925c85ad8d44ad58c0fe00f8ada2954def14af))
* keep separate segment stores for different Strava cohorts ([995c7bb](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/995c7bb17c6ccb04db0d1d5c7bed9185d61c39db))
* launch Chrome at full desktop width for a stable login layout ([71171ba](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/71171ba3d5142925c72cb0c4361d9438e96279c3))
* let stage date fields accept typed text, keep calendar popup ([7a443cb](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/7a443cb076c6f7ef18d2a21f07a1d095c28c18ba))
* persist the auto-refresh toggle and interval to the config ([09aa787](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/09aa7874bc1cb72494d3b9eae9512e1fce2ffa79))
* select the visible login field, not Strava's hidden mobile copy ([2ab98ac](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/2ab98ac5e0416eb08fec968fe83f1e97bb994219))
* show a zero hour field so result times are uniformly H:MM:SS ([16a9d73](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/16a9d738d8318193630fd6f14ddf6ad3f3942ac0))
* skip persisting the segment store when a scrape returns no rows ([15728cb](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/15728cbf3a312fc275f5238dd82e441734f44935))
* tolerate a corrupt segment store file instead of crashing generation ([967b55a](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/967b55a711daddd839eb6e8b8f9f99707bea283f))
* tolerate a null race_info block when loading a config ([1439e50](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/1439e50aca830a9a6f0105dcdfa08c29c47f0fc9))
* update a stage tab label when its name field changes ([eef834e](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/eef834e31cabb8c050e7c07007c52eb42a12d2b1))
* wait for the cookie banner to disappear before filling the login form ([99a704f](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/99a704f5e12b82cc965b62d5440e660a9b24058f))
* wait for the Strava login form and tolerate its markup changes ([bed7998](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/bed79980db60b41cdc420511a3020fb0db4d74fc))


### Documentation

* add docstrings to the Strava-statistics render helpers ([fce6df6](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/fce6df6b75215b442ea50e3260126b554cd06927))
* add setup, pre-commit, and contributing instructions to README ([7946b82](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/7946b8248ac1c579e9020224d078254725320878))
* describe the per-segment store, window selection, and tree backups ([ddb3dcf](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/ddb3dcfc742bbcad9e79212ae7f0301926c60110))
* document the implemented generator workflow in the README ([4334b15](https://github.com/dchernykh1984/StravaProtocolGenerator/commit/4334b1554f1d762f42f0cbf10a1c0107c8d89c1c))
