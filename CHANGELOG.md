# What's new: Integra MBF costing engine
Each entry says what users will notice.

## 1.52, 30 Dec 2026: Work centers by assembly, and a PDF to print
- **The Work centers tab is grouped by assembly**, like the parts breakdown: each assembly opens and closes (with expand all / collapse all), its own route first, then its parts.
- **PDF (landscape) button:** every costing also writes workcenter.pdf - A4 landscape, by assembly, one row per part with its workcenters as milestones in department colours, the share of alike products under each step, confidence and measured accuracy. Older costings get it when costed again.

## 1.51, 30 Dec 2026: Work centers per part
- **New tab on every product: Work centers.** Each part of the latest costing shows the workcenters it goes through, in factory order, as milestone steps (department colour, operation, machine, and the share of alike products that use the step). Open a part to see why: its component type, the most alike products, the steps fewer than half of them use, and the measured accuracy.
- **Where the routes come from:** a routing knowledge base learned from the SAP routings of 2024-2025 (522 products, 14,264 routed components, 37 customers). Each part takes the workcenters most of the 5 most alike products use (alike = they have the same components, and the same kind of furniture). Customer and product names never become component types.
- **How accurate:** measured by leaving each product out and predicting it from the others. High confidence: 90% of predicted steps right, 87% of the real steps found; medium 83% / 81%; low 65% / 61%. It is not a time study: the SAP routings have no run or setup times.
- **To switch it on:** upload routing_kb.json on the Standards page (kind "Routing knowledge base"), then cost the product again. The file is the factory's process data, so it is kept on the platform, not in the code repository.

## 1.50, 30 Dec 2026: R&D DWGs read sheet by sheet; more PDF sheets read; a newer DWG reader
- **R&D DWGs now work.** A drawing from AutoCAD Mechanical / Mechanical Desktop (Haven 30) failed: the old DWG reader rejected the file, and the engine looked only at model space, which holds a 3D model. The worker now uses LibreDWG 0.15.9679, and each layout of the DWG is read as one R&D sheet, like the PDF: title block, the parts list (name, quantity, material), the bold dimensions (style "KD bsr"), notes, sheet number and corner mark. Haven 30: 24 part sheets, 8 assemblies, 42 pieces, priced (0 formula errors, 77.94 USD); 2 empty title blocks filled from their mirror sheets; stone top and sink listed as bought-in.
- **PDF sheets (Bellawyn 72):** sizes written at 45 degrees are read whole (141 and 42 were read as single digits); stone tops, sinks and metal handles are bought-in items listed with the hardware for a price; PLY SENGON / PLYWOOD map to the form's plywood. Bellawyn: unclear sheets 13 -> 7.
- **Sheets whose sizes R&D wrote in plain text (not bold):** the AI check now proposes thickness, width and length too - only numbers written on that sheet are accepted (checked in code); a person accepts them like the other proposals.

## 1.49, 30 Dec 2026: PDF sheets - code rules from Haven, and an AI check for what code cannot complete
- **Another view is not another part:** a sheet with an empty title block that carries a named sheet's corner number and its width and length is recognised as another drawing of that part (Haven 14a and 15a: the partition panels with the drawer rails fitted) and is not costed twice. Both checks are needed: Serena carries one corner number on two different parts.
- **Colour of the order:** notes like "WARNA WARM WALNUT MENGGUNAKAN MAHONI / WARNA SIERRA OAK MENGGUNAKAN PINUS" are read; the PDF card asks the colour once and sets the material on every part it applies to (Haven: 4 parts).
- **"BAHAN KELIPATAN 4"** is shown as a cutting yield (one strip makes 4 pieces), never used as a quantity.
- **AI check (when the costing asks for AI, the default from the home page):** only the sheets code could not complete go to Claude, each with its own picture and its assembly sheet's. It proposes name, quantity (counted in the drawings) and material, and says where it saw them. Parts show an "AI" badge; open one to see the proposal and **Accept**, or **Accept all** on the PDF card, then Save edits / Cost again. Sizes are never changed by the AI. Serena sends nothing; Haven sends 14 sheets (estimate about $0.25-0.30 per costing).
- **A part's name can be saved** with the other edits (used when accepting an AI name for an empty title block).

## 1.48, 24 Dec 2026: edits survive a refresh; Haven's parts in their assemblies; loose parts show their cost
- **"Save edits" button:** part, hardware, % and finishing edits are kept on the costing (a refresh or another computer shows them); the browser warns before leaving with unsaved edits. "Cost again" makes the new costing and Excel from them.
- **Material is chosen from a list** (MDF, particle board, LVL, plywood and the costing's woods) instead of typed.
- **Fixed: parts with no assembly showed no line cost** (Haven: 0.00 USD for "Loose parts"). The Excel now lists them under their own heading "PARTS WITHOUT AN ASSEMBLY" instead of under the last assembly.
- **PDF sheets:** a part whose name words are all in an assembly's name belongs to it (FRAME BELAKANG ATAS in RAKITAN FRAME BELAKANG ATAS; same on Serena, as R&D's sheet has it). A sheet with an empty title block drawn among an assembly's sheets belongs to that assembly; when it has exactly the sizes of a named sheet (the left part drawn again for the right) it is costed with that sheet's material and quantity, marked to confirm. Haven: 5 parts recovered, selling 123.63 -> 143.21 USD; 11 sheets still need quantity and material.

## 1.47, 23 Dec 2026: edits priced at once; volume and veneer on the Costing page; Haven's missing parts
- **Edit a part's size, quantity or material and its line cost changes at once**, with Direct material and the selling price below it; the part shows **"edited"**. "Save and cost again" keeps it in the costing and the Excel; the part keeps its "edited" mark there.
- **Fixed: saving an edit on a PDF costing was refused** (it asked for a views file a PDF costing does not have), so nothing changed.
- **"No finishing" in the cost summary now shows Finishing 0 and the new selling price at once.**
- **Volume by material (m³) on the Costing page**, and each part's volume in its detail.
- **Veneer on PDF costings:** a part whose sheet says "MDF + VENEER" (or "+ VEN") gets its veneer line (board: face and back; solid wood: one face; asked to R&D).
- **PDF sheets (Haven 60):** a bold note ("1 LEMBAR JADI 8 PCS") is no longer read as a size (the sink support panel was "unclear"); a vertical size keeps its decimals ("576.5"; the shelf frame was "unclear"); a sheet whose title block was left empty is listed with its sizes and a question instead of disappearing (16 such sheets on Haven, e.g. the right shelf panel and the pallet frames). Fill in their quantity and material on the part to cost them.

## 1.46, 23 Dec 2026: volume by material in every comparison; a PDF pallet is costed again
- **Compare with R&D now shows the volume (m³) per material on both sides** (every line's T x W x L x qty), so you can see whether a price difference comes from the material or from something else. The Excel download has the same table on its Summary sheet and m³ per line (manual, engine, difference) on the line sheets.
- **Fixed: on a PDF costing, parts longer than the product (a pallet's 1715 mm frames) were left out of the costing** once the product's size was read correctly. A size read from an R&D sheet is now always costed; the check still holds an AI-drafted part longer than the product.

## 1.45, 18 Dec 2026: finishing in the cost summary; installation sheets are not parts
- **The cost summary now has a finishing choice:** any finishing system of the MBF form, or **No finishing** (for example when R&D's sheet has none). "Save and cost again" applies it with the % you typed for labour, overhead, margin and defect.
- **PDF sheet sets:** installation sheets (PEMASANGAN ..., for example fitting the sink into the stone top) are read as instructions, not as parts to cost. Serena 60 now reads 61 of 61 component sheets in full (vs drawing 100 %).

## 1.44, 18 Dec 2026: every wood the costing form knows; truer comparisons with R&D
- **Parts in pine, sungkai, karet, jati, mango and the other woods of the MBF form are now costed** (before, only mahogany and mixwood; a pine drawer box was left out of the costing). The form's four wood slots follow the woods the parts use; a fifth wood is asked.
- **Compare with R&D reads R&D's codes in either case** ("M1" is MDF): material agreement on Serena 60 went from 29 % to 100 %.
- **A part the engine has but did not cost is shown as "in the engine, not costed" with the reason**, not "missing in the engine".
- **PDF sheet sets:** the product size is read when written "1524 ( W ) x 560 (D) x 952 (H)" (before, the carton was sized from the largest parts), and a square panel such as 15 x 600 x 600 is no longer "unclear".
- **The PDF page zoom works** (the page itself grows, up to 400 %).

## 1.43, 18 Dec 2026: mock-up and buyer drawings as PDF; the vanity DWG no longer stops at the planner
- **A PDF that is a drawing (views, sections, dimensions: an R&D mock-up or a buyer drawing) is now costed like a DWG:** the engine makes it into a drawing at true size (the scale comes from its own dimensions), then the AI agents draft the breakdown, the parts are **redrawn over it**, every size is proven against it and the MBF is made. Labels written on dimensions ("441 Top panel") and the material list go to the AI as written. Tick "Use the AI agents" for these.
- **Drop several PDFs together when one drawing is split over several files** (for example page 1, 2 and 3): they are read as one drawing, in file-name order.
- **An R&D sheet-set PDF still costs with no AI,** and now shows a "vs drawing" score: the share of its component sheets read in full.
- **The PDF page viewer zooms:** the - / % / + buttons, or Ctrl + mouse wheel; drag to move. Pages are kept sharper for this.
- **A drawing whose dimensions are plain text (a Rhino export) no longer stops at the planner** when the AI cites the written number (the vanity stopped on its height 952).
- Editing a part of a PDF costing and costing again now works.

## 1.42, 18 Dec 2026: cost R&D's working-drawing sets from their PDF
- **Drop R&D's working-drawing set as a PDF** (plotted from AutoCAD, so its text is real text) on the home screen. Each component sheet's title block gives the part's name, quantity and material; its bold numbers give the finished sizes. The costing runs straight to the MBF **with no AI**, so it costs nothing in AI spend.
- **The Costing page shows each part's own sheet:** pick a part and its PDF page appears in the drawing pane, with "From the PDF drawing set": sheet, page, which sizes agree with their dimension line, premilling (cut) size and sheet yield when written. The top card shows what was read (sheets, pieces, sizes checked, sheets unclear). **"PDF as read (.xlsx)"** lists every sheet for checking.
- **What is not guessed:** a sheet with unclear sizes, no quantity or a material the MBF cannot cost (for example engineered stone) is kept in the list, not costed, and asked as a question. Edge veneer written on a sheet is asked too (not costed yet). Packing assemblies are no longer given finishing.
- **Compare with R&D now also takes R&D's working-drawing PDF** as the answer key: parts, sizes, materials and quantities are compared; the price is not (a PDF has none).
- **Engine settings > Reading the drawing > "PDF drawing sets"**: finished or premilling size, quantity per product or per set, the material names, the dimension-line check.

## 1.41, 18 Dec 2026: sizes written as plain numbers count as proof
- **"Proven 1:1" now also accepts a size written as a plain number** (for example from an exported drawing whose dimensions became text, or "18 3/8 [467]" inches with the mm in brackets) when the number equals the size, sits between the part's two drawn edges, and both edges are drawn in that view.

## 1.40, 18 Dec 2026: drawings kept on a layout sheet are read
- **A drawing whose model space is (almost) empty is now read from the layout sheet that holds the most lines** (the run log says which sheet). A vanity file exported from Rhino kept the buyer's whole drawing on its "SAMPLE" sheet; before, the engine found nothing.
- **Old-style 2D/3D polylines (written by Rhino and other exporters) are now read as lines.**
- **For such a drawing, only the notes on that sheet (and in the blocks placed on it) are read.** The vanity file's other 42 sheets had produced 1,301 notes for the AI to acknowledge; now 227 (36 distinct texts).

## 1.39, 18 Dec 2026: a drawing the engine cannot read stops at once, with what to do
- **A drawing with (almost) no readable lines now stops at the first step, before any AI is used,** with the reason and the fix: for example "its views are Autodesk Mechanical Desktop drawing views ... turn them into plain AutoCAD lines and drop it again", or "the reader read only the file header: AUDIT, save as 2018 DWG". Before, such a file reached the AI agents as an empty drawing.

## 1.38, 18 Dec 2026: "Proven 1:1": every size checked against the drawing
- **A new figure on the Costing page, "Proven 1:1"** (under "vs drawing"): the share of part sizes the drawing itself proves: a written dimension on both edges, the edges drawn in two views, a line drawn edge to edge, or the part's own outline. Hover it for the sizes still to check.
- **Each part in the list shows "check W one view" (for example) when a size is not proven,** and the part's detail says how each size is proven, with the dimension that proves it.
- **Parts the AI placed a few mm off the drawing are moved onto its lines** before the check (sizes never change). On the replayed console this also raised "vs drawing" from 85 to 87 %.
- **The AI inspector now works through the sizes the drawing does not prove.** It may change one only with evidence from the drawing; otherwise it stays as a question.
- **Engine settings > Reading the drawing > "Prove every size (1:1)"** holds the switches and tolerances.

## 1.37, 17 Dec 2026: an AI costing is the drawing's own breakdown, nothing from other products
- **No more "rule A12 / N18 / N19 wants ... kept the drawing size" messages.** Those rules were learnt from R&D's costings of other products and buyers (nightstands, BJS). They no longer run on an AI costing at all; a parts file a person writes still gets them.
- **Each remaining message is shown once** (some were shown twice).
- **New costings start with sizes exactly as drawn.** The "R&D sizing rules" switch now only adds R&D's general allowances used for every buyer (+10 on skins, net cross strips, pallet skids). Turn it on when you want the costing closer to R&D's cut sizes.
- **The AI builder no longer sees other products' materials;** the material comes from this drawing's notes only.
- **Compare with R&D uses no AI:** it is the same as before, plain code.

## 1.36, 17 Dec 2026: two sizing errors fixed; search the parts
- **A panel inside its frame keeps its drawn size.** R&D's "+10 on a skin" rule was also stretching panels that sit inside a frame (a dust panel in the base frame) to the whole frame's size. Only panels on the outside are skins now.
- **A veneered board is costed at the board under its veneer.** A skin drawn as board + veneer was costed at the next, thicker board; it now takes the board the drawing shows (never thicker than drawn).
- **Search box above the parts list:** type any words (name, assembly, material, a size such as 341) to see only the matching parts.
- **In the drawing, when two parts have the same outline (a front rail and the rail right behind it), hovering names the one you see.**

## 1.35, 17 Dec 2026: no missing price from an unknown finish
- **A finish written in the drawing's own words no longer breaks the costing.** The engine uses one of the MBF form's finishing systems; when the drawing names something else, it uses the general default and asks R&D which system it is. Run 42 had no price because of this.

## 1.34, 17 Dec 2026: comparison runs open again; run time on the dashboard
- **Opening a comparison run (for example run 41) no longer shows "This page could not be shown".** A comparison with R&D is stored as a run of its own, which is why run 41 exists next to costing run 40.
- **The product dashboard's costings table shows how long each run took** ("Took").

## 1.33, 17 Dec 2026: no more missing price from a 0 price; drawn sizes kept; a model per agent
- **A board priced 0 in the price list no longer breaks the costing.** The engine picks the nearest thickness that has a price, and a 0 in an uploaded list is treated as "no price" (the form's own price stays). Run 40 had no price because of this.
- **Sizes the AI read from the drawing are kept:** R&D's buyer-specific drawer rules may only flag them. Drawers whose faces differ by a few mm are one drawer type, so a chest's 4 drawers are no longer costed as 1.
- **Engine settings > AI agents: choose the model of each agent** (reader, planner, builder, inspector) from a list: same as the default, Opus, Sonnet or Haiku. Each change applies from the next costing.

## 1.32, 17 Dec 2026: every AI cost visible; cheaper inspector; clearer formula errors
- **The progress view shows the AI flow as it runs today:** Extract, Reader agents, Planner agent, Measure the drawing, Builder agent, Check & inspector agent, Finishing & R&D's rules, Costing. Each step shows its time and AI cost, and the AI total counts every call. Before, the builder and inspector (most of the cost) were not shown.
- **The inspector may take at most 8 tool turns** (it had 20, like the builder). This lowers the cost of a costing; the setting is in Engine settings.
- **When the MBF has formula errors, the message names the first broken line or price cell,** not the totals at the top of the form.

## 1.31, 17 Dec 2026: strict confidence, the AI resolves what it missed, materials by name
- **Confidence "high" now means certain:** the part is on drawn lines in two views, every piece is drawn, every size has a source on the drawing and nothing is open for R&D. Otherwise it is "medium", and hovering it says which check failed. This applies to new costings.
- **After drafting, the AI inspector now runs once by default** and works through what the drawing check found: drawn lines no part explains, pieces missing from the redraw, sizes without a source. A change is kept only when the check improves. Each costing spends a little more on AI.
- **The AI drafter (builder-7) learned from R&D's check of a dresser costing:** no part is invented to use up a hatched piece; legs and feet run to their hidden end; small cleats and blocks are read along every axis; copies are counted in every view.
- **The parts breakdown names materials** (Mahoni, Mixwood, Sungkai, MDF, PB, LVL sengon) instead of codes.
- The accuracy aim (95 % at each level) is written in the spec.

## 1.30, 17 Dec 2026: R&D sizing judged by data; clearer price list upload
- **Every comparison with R&D now scores sizes two ways from the same costing:** the sizes it costed and the sizes as drawn, plus how many lines differ only by R&D's spare. This shows on each product whether R&D sizing helps or hurts, with no second AI run.
- **The veneer species read from the drawing's notes now applies with R&D sizing off too.** It is read from the drawing, so it is not one of R&D's sizing conventions.
- **Price list upload:** it now says which category words it did not understand and how many rows each, and it accepts the usual names (HW, Aksesoris, Kayu solid, Cat, Board ...). The full list of warnings is shown, not cut off.

## 1.29, 17 Dec 2026: R&D's general sizing on AI costings
- **AI costings now apply R&D's general conventions after reading the drawing as drawn**, when R&D sizing is on. Only conventions R&D uses for every buyer are applied:
  - every board panel and skin is cut at its drawn assembly size + 10 mm (a door: its drawn size + 10);
  - the face veneer is the species the drawing's notes name (sungkai or mahogany), and every board skin is veneered;
  - every costing gets pallet skids from the carton size, and R&D is asked to confirm their width and how many short ones.
- Each change is listed on the run ("5e R&D general sizes"). Switching R&D sizing off gives the drawn sizes back.
- R&D's own construction habits (which strip runs through, extra klos blocks) are not copied: the engine follows the drawing there.

## 1.28, 17 Dec 2026: complete redraws, a stricter "vs drawing", tidier product dashboard
- **Every copy of a part is drawn on the redraw.** Back feet, back stiles and the other side of a frame are now placed by mirroring a drawn copy, and only where the drawing shows them. Before, DR1's plan showed 2 of its 4 feet.
- **"vs drawing" now drops when parts or pieces are missing from the redraw.** It averages three checks: drawn lines explained, parts on drawn lines, and pieces drawn. The costing page lists the parts with pieces missing. Scores from before today are not comparable.
- **The product dashboard's tables sit in their own cards** with a heading ("Costings", "Comparisons with R&D").

## 1.27, 17 Dec 2026: live cost summary; the AI breaks down everything drawn
- **Changing labour, overhead, margin or defect % updates the USD values at once** (shown in green), with the same formulas as the MBF form: the other lines and the selling price move too. "Save and cost again" keeps them.
- **The AI now breaks down every drawn assembly into parts**, whatever its material: a base or stand becomes legs, aprons and rails with their sizes, as R&D does. When a note says a part is metal, it still lists the members and asks R&D whether they are made in wood or bought in. Only loose bought-in items (a stone or glass top, a mirror) stay as one hardware line. Shelf pins are added for adjustable shelves. A new costing is needed to see this.

## 1.26, 17 Dec 2026: a frame round a view no longer shifts the redraw
- When a drawing has a frame drawn round a view (the 4-door console's front view), the engine now places the product inside the frame, not on it. Before, the console's front view was drawn about 100 mm off, which made parts look missing and lowered "vs drawing". A new costing is needed to see the effect.

## 1.25, 17 Dec 2026: drawings with joined views; tidier drop screen
- **A drawing whose views are joined by a centre line or a floor line is now read view by view.** Before, such a sheet (the 4-door console) was read as one big view, so the agents could not separate front, plan and side; that costing scored 12 % against the drawing. DR1's front view and underside view are also separated now. A new costing is needed to see the effect.
- **The drop screen no longer asks for a supplier** (it is set on the product's details); the costing name and the R&D sizing switch sit on one row.

## 1.24, 16 Dec 2026: Rule review
- **Engine settings > Rule review** lists the 10 rules that change numbers on every product, with what each does and a recommendation, and an **In use** box per rule. Untick one to switch it off: it then only flags what it would have changed (saved at once, regression check after).
- **A15 (remove or merge parts) is marked "review"**: it is applied to every product, but the rulebook rates the R&D practice it rests on (N24, N25) as seen on one buyer only. Nothing is switched off until the owner decides.
- The same page shows the rulebook's evidence for every R&D convention: how often it held on R&D's sheets, overall and for the weakest buyer. Seven conventions used everywhere failed for at least one buyer (S03 carton, S07 / S09 / S13 / S14 drawer box, D1 / D2 sizes): "review" in the list.
- The 11 rules that depend on a buyer or collection table only flag now (no buyer tables are used).

## 1.23, 16 Dec 2026: Engine settings saved as you change them
- **Engine settings has its own side menu** with five groups (AI agents & budget, Reading the drawing, Costing, Rules, Quality checks), a search box and a "Saved changes" history. Rows are compact: name, what it does, its safe range, and the value.
- **A change is saved at once** (no "Propose change"): numbers and text when you leave the field or press Enter, on/off and choices immediately. A value outside its safe range is refused with the reason. A "changed" tag marks values that differ from the engine's default.
- **After each save the worker runs the regression check** on the stored products and the page shows how many differences it found (the full report is in "Saved changes").
- The page now shows the live values (the repository file with the saves on top); before, without GitHub connected it showed the engine defaults instead of the values in use.

## 1.22, 16 Dec 2026: one page per product; editable cost factors; hardware in the breakdown
- **Each product has one page** with a top bar: **Dashboard** (latest costing: material, selling price, vs drawing, vs R&D, AI spent; every costing and every comparison), **Costing** (the breakdown, redraw and costing of a run), **Compare with R&D** (upload R&D's workbook here and see where the engine differs), **Runs & files** (details, input files, runs). Dropping a drawing opens the new product's page.
- The separate **Costings** and **Compare** menu items are gone (the Costing studio page lists every product); old links open the right tab.
- **Labour, overhead, margin and defect %** can be changed in the cost summary; "Save and cost again" recosts with them (no AI). They must stay below 90 % together.
- **Hardware is listed in the parts breakdown** (its own group: quantity x price in IDR, USD), editable like a part.
- **No buyer table and no buyer price book** on the drop screen or the product details any more (one general standard; prices from Master data). A buyer name in the file name no longer picks a buyer table.

## 1.21, 16 Dec 2026: Master data and prices
- **"Standards" is now "Master data"** in the menu. Its new Prices section holds:
  - **Price list**: download the template (every board, veneer, solid wood and finishing rate the costing form prices, plus hardware rows to fill in), change prices in Excel, upload it with its month. It is used by every costing; rows without a price keep the form's own price; items the form does not know are reported. "Current list" downloads what is in use, ready to edit again.
  - **Exchange rate**: one IDR per USD rate for a month, used by every costing on top of the price list.
- **Hardware lines are priced from the price list by name** (a line takes the price of the list item whose words it contains). A line still without a price is asked to R&D.
- Every costing records which price list and rate it used.
- Fixed: a price list holding no boards (only hardware or only a rate) left AI-drafted boards at drawn thicknesses the form cannot price.
- Tested without any AI call on NI2's run 31 (local price list with NI2's hardware, 16,000 IDR/USD): 35.04 -> 79.17 USD selling price, 0 formula errors.

## 1.20, 16 Dec 2026: finishing in AI costings, one general standard
- **AI costings now cost finishing**: each assembly's finishing box is measured from its drawn parts and given a finishing code by the general rulebook when the AI gives none; R&D is asked to confirm the codes and the finishing system. NI2 had costed 0 for finishing.
- **Solid legs and frames stay mahogany**: a part the AI did not mark hidden is no longer costed as mixwood.
- **Hardware with no price is listed as a question** instead of silently costing 0 (prices come with the Master data price lists, next).
- **One general costing standard** (`standards/general_standard.json`): AI costings no longer copy a buyer's (BJS) settings from the product they were patterned on. The values are the ones costings used until now.
- A saved AI draft costed again gets the same draft check as a live one.
- Tested without any AI call: NI2's run 31 replayed locally rises from 35.04 to 60.19 USD; every part line the platform had costed comes out the same, except three drawer quantities the replay could not rebuild.

## 1.19, 16 Dec 2026: comparing with R&D's costing, and parts missing from AI costings
- **Every part now reaches the costing sheet**: when the AI named an assembly heading differently from its parts (e.g. "carcass / front frame" over parts of "carcass"), those parts were left out of the MBF without a word. NI2 lost 17 of its 30 parts this way: the case frame, back, lower shelf, posts and feet. The costing now stops with a clear message if any part would be left out.
- **R&D's own revision of the form is read**: its summary sits on other rows, its DM line leaves out hardware and packing, and some lines are spelled differently (MARGINT, Agen com).
- **R&D's totals are found by their labels**: a manual costing laid out on other rows than the engine's form no longer gives wrong totals (NI2: R&D's selling price had been read below its own material cost, so "Price vs R&D" showed +166 %; it is in fact the engine that is far below R&D).
- **A manual costing whose totals cannot be read shows no price difference**, with a message saying so, instead of a wrong percentage. The parts comparison is unaffected.
- The per-line costs of a manual costing are read from the sheet chosen for it, not from the workbook's first sheet.

## 1.18, 16 Dec 2026: reading fixes after DR1 run 30
- **Drawer fronts and other pieces take their length from the plan cut at their own height**: DR1's top-row drawer faces read 473.5, not the lower drawers' 733.5, and the automatic length fix no longer copies the wrong length.
- **A plan drawn almost only as hatches is lined up with the other views**: DR1's bottom plan sat 6 mm off; its pieces now merge with the same pieces in the other views instead of appearing twice.
- **The AI builder lists every drawn piece**: a piece it cannot name or whose material is not written (e.g. the squares inside a counterweight frame) is listed with a question to R&D instead of being left out.
- Replaying DR1 run 30 offline: 160 of 170 drawn wood pieces right (was 156). The next live run will show the real effect.

## 1.17, 15 Dec 2026: fixes after the first DR1 costing
- **The redraw shows every piece, not one per part row**: a part with quantity 7 is drawn 7 times, at the drawing's own copies where they are measured, else mirrored across the width (DR1: 53 boxes became 122; the drawn lines the parts explain rose from 42 % to 66 %).
- **Pieces the drawing cuts at full length keep their full length**: after the AI builder answers, a part sitting on a measured piece with the same cross-section takes that piece's length (DR1: side frame rails 347 -> 477, counterweight rails 612 -> 692, its end blocks 286 -> 200). A length taken from a written dimension is never changed. Each change is noted on the part.
- **Costing studio list: "AI spent" in place of "Selling price"**: what each costing's AI calls cost (cached answers count 0). The selling price stays on the costing page.
- **The MBF no longer shows #N/A in an AI costing**: assembly headings are written without sizes (a heading with sizes 0 was priced as a part).
- **"vs drawing" counts drawn lines fairly**: the share of all drawn lines the parts explain, each view weighted by how much it draws. Before, a nearly empty view counted as much as a full section (DR1: 29 % became about 45 %). Older costings keep the score they were given.
- The AI builder no longer assumes a joint layout (e.g. rails between stiles) where the drawing cuts the piece and gives its length.
- **An AI costing no longer ends with nothing when the builder runs out of turns**: its last complete answer is used, and any size whose source did not hold is shown as unsourced for R&D (DR1 run 25 lost 1.14 USD this way). The builder now has 20 turns (was 12) and is asked for its answer two turns before the end.

## 1.16, live 15 Dec 2026: the crew - AI agents that measure before they write
- **The AI now drafts with the crew** (Engine settings, llm.flow = "crew", the default; "revise" brings back the earlier flow): the engine first measures every cut piece on the drawing's sections; a **builder** agent names and assembles those pieces and measures anything else it needs on the drawing itself; an **inspector** agent looks at what the drawing check finds wrong and proposes fixes, kept only when the check improves.
- Every size in a crew breakdown says where it came from (a measured piece, a dimension, a measurement, a text); a size the AI could not source is shown as unsourced instead of guessed.
- 15 Dec: the crew's costing no longer fails when a drawn board is not a stocked thickness (it is costed at the nearest stocked board, the drawn thickness kept); views placed a little off are lined up before measuring; the inspector is off by default.
- Every AI costing stops spending at 10 USD (Engine settings, llm.budget_usd_per_run); the crew is asked for its answer before that. The token cap no longer stops a costing while a USD cap is set (the first DR1 costing stopped at 200,000 tokens with 1.53 USD spent).
- Against the drawing itself (NS 3 DRAWER, one live run, 11 Dec): 83 % of the drawn pieces fully right, 93 % of sizes (the earlier flow: 3 % and 47 %). Not yet measured on another drawing.

## 1.15, 11 Dec 2026: better reading of real drawings
- Views joined by a center line or by a sheet border are now read as separate views, and each dimension belongs to the view it is drawn at (a sheet border no longer takes them). Check it with Drawing as read on any costing.
- Snapping parts to the drawing's dimensions is available as a setting (Engine settings, snap), off: on two real drawings it did not improve sizes.
- Note: a drawing costed before this change is read differently now, so its next AI costing is a full run, not reused answers.

## 1.14, 10 Dec 2026: see what the engine read, fairer comparisons, Excel everywhere
- **Drawing as read (.xlsx) and Views as read (.png)** on every costing: each group of lines the engine took as a view, every dimension (value, view, the two points it measures between), every text and note. Use it to see whether a wrong size comes from reading the drawing or from drafting.
- **Comparisons pair parts better**: R&D's short names (tgh, samp, blk, bwh) and the engine's longer names now pair, so fewer parts show as missing when they are there.
- **Every download is Excel**, including the accuracy record and older comparisons.
- The vs drawing card says what its number is made of.

## 1.13, 10 Dec 2026: confidence rating, damaged drawings
- **R&D sizing rules off now really costs the drawn sizes**: each part's width and length come from the box drawn over the DWG (no R&D spares). Before, an AI costing came out the same with the switch on or off.
- One costing with an error in its MBF totals no longer empties the dashboard list or crashes a page; the costing page names the MBF cells with errors.
- A costing page no longer opens blank: if part of its data could not be prepared, the page says what and shows the rest; any page that fails shows the error and a Try again button.
- **Confidence rating revised**: round or turned parts (bun feet) are judged by their outer box instead of a straight outline; a part whose size is written as a dimension on the drawing is high; open questions no longer lower the rating and show as "? n open" next to the part, listed under "Open for R&D".
- A costing no longer fails at the MBF step with only "exit status 1": texts with hidden control characters are cleaned, a long AI breakdown is fitted into the form (repeated lines merged; hardware beyond the form's rows, 12 for buyers who cost hardware as added cost, combined into one "Other hardware" line with the same total), and any other problem shows its real message.
- A drawing whose reader output has a few damaged values no longer fails (at step 0, or at the drawing check after the drafter): the damaged values are skipped and the run log says how many. If a drawing still cannot be read, the message says so and suggests saving it again from AutoCAD as 2018 DWG.

## 1.12, 10 Dec 2026: accuracy tracker, comparison download
- **Accuracy tracker** on the Costing studio dashboard: every costing's "vs drawing" score and every comparison with R&D (breakdown found, sizing agreed) on one chart against the 90 % target, plus one row per drawing (first and latest score, price vs R&D). "Download record" saves every score as a CSV.
- **Download a comparison**: on a comparison page, "Download Excel" gives Summary, Where it went wrong, All lines and Only in the engine, with the differing sizes in red on both sides. Comparisons made before today download as CSV (upload R&D's file again to get the Excel).
- A comparison now shows, per confidence level (high / medium / low), how many of the engine's parts were exactly right, so the confidence rating can be checked against R&D.

## 1.11, 10 Dec 2026: real drawing fixes, cleaner screens
- An AI costing no longer stops on a picture or note in the drawing that the AI did not read: it becomes a question for R&D and the costing finishes.
- Tables fit their rows (no scroll bar inside), all in the same card style; "Add person" and "New product" are buttons above the table that open a form.
- Token usage: spend per day is a line chart.
- Decision numbers (D-...) no longer appear on the screens.

## 1.10, 10 Dec 2026: real drawings
- The AI agents now read real buyer drawings (approved by the owner as DX lead, D-34). Before, only the synthetic test drawing could go to the AI.
- Production still uses the shared test login: anyone with the password can open every costing (banner on every page).
- Simpler cards: "vs drawing" and "vs R&D" are separate cards; short labels instead of long explanations; the costing name is no longer cut off.

## 1.9, 10 Dec 2026: switchable R&D sizing, accuracy scores, suppliers
- **R&D sizing rules on / off**: when you start a costing (and on the costing page for Run again). Off: the costing uses the sizes exactly as read from the drawing; the rules only flag what they would change.
- **Accuracy instead of selling price on the dashboard**: "vs drawing" (how much of the drawing the parts explain, and how many parts the drawing really draws) on every costing, and "vs R&D" once you upload R&D's Excel on Compare. Both also on each costing page.
- **Supplier master data**: upload ITG's supplier list (Excel, CSV or JSON) on Standards; choose the supplier, or None, when you start a costing. Shown on the costing; prices do not use it yet.
- The AI spend on screens now includes the live test runs made on 9-10 Dec (18.17 USD).
- The Standards upload form no longer overlaps; the start options fit their card.

## 1.8, 10 Dec 2026: your agent flow, clear stops
- The AI flow now follows your diagram: after the drafter, the engine draws the draft over the DWG and compares the two drawings, then the drafter revises its breakdown once with every mismatch. A change is kept only when it makes the drawing match better. The reviser after costing is no longer used for AI drafts.
- **Pause, Resume and Cancel** while a costing runs: Pause stops after the current step (nothing done is lost), Resume continues where it stopped (the steps already done reuse their AI answers at no cost), Cancel stops it for good.
- AI drafts are checked by code before costing (materials, board thicknesses the price book stocks, sizes, quantities, veneer sides), and the drafter now adds finishing codes and the standard hardware by the rulebook. On the synthetic test drawing the price moved from -36 % to -11 % against R&D's (hand-written parts file: -6.5 %).
- Each AI agent can use its own model (Engine settings > AI agents): Claude Sonnet 5.5 costs half of Claude Opus 5.5.
- The progress card shows the AI spend of each step and the total so far, updated after every AI call.
- A costing that cannot use the AI on a drawing now says so at once, instead of stopping at an unexplained form.
- The "notes on the drawing" form asks one clear question per note (repeated notes such as "MDF" x 3 are one question), with one-click answers; errors show next to the button; "Run again" says what it does.

## 1.7, 9 Dec 2026: tables, step times, run details as cards
- Every table has a frozen header, a filter box, sortable columns and pages of 10, 20, 50 or 100 rows.
- Parts: the list beside the drawing folds by assembly (with each assembly's cost), and a new **Parts breakdown** table under the workbench shows every part in one table, grouped by assembly; click a group to fold it, click a part to show it in the drawing.
- **Time per step**: the progress card and the run details show how long each step took, the slowest step and the total, so you can see where a costing spends its time (recorded for costings run from this version on).
- **Run details** is now cards: price, direct material, time taken and AI spend at the top; one card per step with its findings in plain words; pictures; the files in a table.
- **Compare menu**: upload a manual costing (Excel) right there: choose the engine costing, the sheet name, then the file.
- One progress design in every state, without the coloured bullets.
- When a costing reaches its AI token limit, it no longer stops: the remaining questions are listed for R&D and the draft is still costed.
- **AI draft sizing fix**: the drafter now writes costing sizes with the rulebook's spares (board skins and faces +10, strips by the strip rules, solid frames net). Before, it was told the spares would be added later, but nothing added them, so drafted panels were costed 10 mm short on each side. A measuring step that snaps parts to the drawn lines was tried and is switched off: on a real draft it made sizes worse.

## 1.6, 9 Dec 2026: clearer flow, live progress, new login
- The steps now follow the AI agent flow: Extract, Reader agents, Planner, Drafter, Redraw & reconcile, Re-breakdown, Costing. While a costing runs you see a progress bar, each step ticking off and short status lines; when it stops you see exactly which step stopped and why.
- The drawing: hover a part to see its name and size, click it (or its name in the list) to highlight it, Isolate to see it alone, Zoom to part.
- Long pages fold by section (comparison, run details, engine settings); the product page lists only its input files.
- "Claude usage" is now **Token usage** (any AI provider); the screens say "AI agents".
- New sign-in page. The engine worker runs around the clock.

## 1.5, 9 Dec 2026: working showcase on rnd-engine.vercel.app
- The main link works for coworkers (test login). The engine worker runs on weekdays 08:00-19:45 WIB, or when started by hand.
- Result page: see each step as it runs and where a run stopped; **Run again**; download the costing (Excel) and the redraw as **DWG** or DXF; click a part to see its size and cost, **edit** its size, quantity or material and **cost again**.
- **Compare**: upload R&D's manual costing on a result page; the comparison shows the price difference, the parts found and where the engine went wrong, costliest first. The Compare menu lists every comparison, so you can see the engine improve.
- **Standards**: upload buyer tables, price books, house rules, rulebook versions, known products (patterns that help Claude draft) and reference documents; the next costing uses them.
- **Claude usage**: tokens and USD per agent, per costing and per day.
- The menu opens with names. Forecast and other forms nobody used are gone.

## 1.4, 9 Dec 2026 (not released yet): costing from the drawing alone, with Claude
- Drop only the buyer drawing and tick "Use Claude": Claude reads each sheet, plans the views and key sizes, drafts the full parts breakdown from the products the engine already knows, and fixes it against the drawing; the engine then builds the MBF costing. No parts or views file needed.
- Every Claude answer is checked against the drawing first: a note it cannot quote is dropped, a size it cannot tie to a dimension or a drawn outline is not used, and a fix is kept only when the redraw matches the drawing better.
- The result is marked "Claude draft". Check it, then press "Accept as this product's parts file"; the next run uses it without Claude. Questions for R&D are listed beside the drawing.
- Money and tokens: each costing shows Claude's spend per step; the Admin page shows the last 30 days, the total since the start, and the spend per step.
- Sending the drawing to Claude stays switched off on the platform until the DX lead approves it; the cost trial uses only the synthetic test drawing.

## 1.3, 9 Dec 2026 (not released yet): Costing studio
- New home screen: drop the drawing (and the parts and views files) and the costing starts. Nothing to type: it is named after the drawing, and the buyer is recognised from the file name (you can change it before starting).
- Results on one screen: every part with a confidence level and the reason, the parts drawn over the drawing (click a part to see its size, cost, rules applied and why), the cost summary, and downloads of the MBF costing (Excel) and the redraw (DXF, PNG).
- New dark look. The 3D view comes in a later phase.

## 1.2, 9 Dec 2026 (not released yet): target engine (D-14)
- "Ask Claude" on a run: Claude reads the drawing's notes once and looks only at the drawing items the engine could not explain, with a small picture of each. Its answers appear as suggestions in the review panel; you still decide and save. Answers are reused when nothing changed, so "Run again" does not pay twice.
- The run page shows Claude's questions, tokens and cost; the Admin page shows Claude's cost for the last 30 days.
- Holdout sets: mark R&D's test products as development or sealed. Every change to settings, prompts or rules is checked on the development set before it can merge (mean score may fall at most 2 points, one product at most 5); results on the Blind tests page.
- Key numbers: enter the 10-15 numbers from the drawing instead of writing a parts file. Today the nightstand template is a draft, so the run stops with the list of formulas R&D still has to give.
- Nothing is sent to Claude until the API key is set, and nothing from the drawing until the DX lead approves (setting `llm.send_drawing_content`).

## 1.0.1, 8 Dec 2026 (not released yet)
- New: `python -m ladder.setkey` puts your Claude API key into `.env` at a hidden prompt (nothing shows while you type), keeps it readable by you only, and checks it with one short call. `--remove` takes it out.
- New: `python -m unittest discover -s tests` checks the key command and the Claude reviser's safety rules without calling Claude.
- Platform, first slice (P1): log in with the test login, see and manage people and roles, and see every change in the Activity list. Runs on your computer with `npm run dev`; Vercel preview once the project is connected.
- Platform slice P2: create products (code, buyer, buyer table, price book), upload the drawing, parts file, views and resolutions (up to 50 MB, checked on arrival), download them again, delete them.
- Platform slice P3: "Start run" on a product runs the engine on its current files. The run page shows each stage, the block reason, the selling price, the pictures of the parts over the drawing, and the MBF to download. Every result is marked "unvalidated".
- Platform slice P4: a blocked run shows what to do. Acknowledge the drawing's notes and pictures, explain unexplained lines or hatched sections, and run again, all on the run page. Each save keeps the previous file version.
- Platform slice P5: Admin screen showing how full the database is (warning at 70%), runs that wait too long, and recent failures.
- Platform slice P6: blind tests on screen. Write the prediction, upload R&D's workbook (which locks the prediction), run, and see the scores beside the prediction. The Blind tests page lists every test; reruns are shown apart as in-sample.
- Platform slice P7: Tuning screen. Change the engine's thresholds within their safe ranges, with a reason; the platform opens a pull request for review (or gives you the new file when GitHub is not connected).
- Claude Code cloud workspace `rnd-engine`: new sessions come with the DWG reader and the Python packages installed.

## 1.0, 8 Dec 2026
- You can tune the engine without touching code: every threshold (when it blocks, flags, matches a line or applies a buyer habit) is in `engine/standards/engine_settings.json`, with its meaning and safe range. `python -m ladder.tune check-all` catches a wrong value before a run.
- `python -m ladder.regress` shows what a change does to every product already run (parts, prices, blocks), before you accept it.
- One command runs any product: `python -m ladder.run_product products/<name>/product.json`. It writes a short run summary saying which rulebook and settings were used and why a run stopped.
- The Claude API key works from your own `.env` file. With `--llm`, Claude answers the open questions; its changes are saved as proposals for you to accept, and unsafe ones are refused with a reason.
- Rule learning is now a reviewed step: code the cause of each difference with R&D in `causes.csv`, collect the evidence, review the tier suggestions, approve a change into a new rulebook version.
- The costing workbook now keeps its totals after the "DWG net (as drawn)" sheet is added (before, some viewers showed blank totals until the file was recalculated).
- Scoring now pairs lines with exactly the same name even when the quantity differs.
- All project documents are in the ITG Starter Kit layout (this repository).
- Results are otherwise the same as v0.9.

## 0.9, 30 Nov 2026
- The team's recheck of the dresser against the DWG is built in: a size measured where the part's edges are drawn beats a label; every part has to be measured or is marked NOT DRAWN; a new "DWG net (as drawn)" sheet sits beside the costing.

## 0.8, 27 Nov 2026
- Learned from R&D's dresser sheet: more BJS habits, side frame layout, offcut model, finishing per member for open frames, K/D carton height. Dresser part score 67% -> 79% (in-sample).

## 0.7, 27 Nov 2026
- Reads how the drawing is drawn: hatched sections and X-boxes must each be covered by a part. Several drawer sizes in one product. Extra price lines removed from the form (price = SELLING PRICE).

## 0.6, 27 Nov 2026
- Stage 4 must close: unexplained drawing lines block the costing until explained. Drawn bolts are counted. A second redraw "as R&D costs it" for buyer habits.

## 0.1 - 0.5, 25-27 Nov 2026
- Pass ladder (read everything, parts, material, cost), rulebook tiers from 15 R&D sheets, redraw and reconcile with the DWG, MBF build and recalculation, scoring against R&D.
