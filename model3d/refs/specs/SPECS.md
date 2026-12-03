# Anycubic Kobra S1 Combo reference specifications

Scope is the **Kobra S1 with the original four-spool ACE Pro**. Width is left to right looking at the front, and depth is front to back. Rear locations are described while looking directly at the rear. Dimensions are in millimeters unless stated otherwise.

## Dimensions and weight

| Item | Value | Source and confidence |
| --- | --- | --- |
| Kobra S1 printer alone, published exterior | **400 W × 410 D × 490 H** | Official nominal dimensions. The English manual prints 400 (L) × 410 (W) × 490 (H) without an axis drawing. A hands-on review explicitly resolves this as 400 wide and 410 deep, corroborated by a separate retailer. The factory label repeats 400 × 410 × 490. Screen angle, handles and external attachments are unspecified in the nominal height/depth. [Anycubic manual, PDF p. 7][manual7] · [Hands-on review][fr] · [LDLC axis labels][ldlc] · [Factory labels photographed on both units][rear] |
| Original ACE Pro, closed, published exterior | **365.94 W × 282.84 D × 234.5 H** | Official nominal dimensions. The manual rounds the first two values to 365.9 and 282.8 and uses L/W for the long front face and depth. The unit label rounds to 366 × 283 × 235. The manual and photos show the long direction across the four spool bays. [Anycubic ACE Pro product page][ace-product] · [Manual, PDF pp. 6–7][manual6] · [Factory label][rear] |
| Stacked Combo, official footprint | **Approx. 420 W × 530 D × 710 H** | Official approximate installed footprint. Manual prints 420 (L) × 530 (W) × 710 (H). W/D interpretation follows the physical arrangement and independently measured width/depth. The exact accessories, cable bends and measurement points used by Anycubic are unspecified. [Anycubic manual, PDF p. 7][manual7] · [Anycubic FAQ][faq] |
| Stacked Combo, one assembled unit | **About 400 W × 450 D × 710 H**, lid closed, with rear cables and hub, external spool holder removed. Depth **about 520** with the spool holder, and opening the ACE lid adds **about 250** to height on that unit. | Owner measurement, rounded to whole centimeters. A separate hands-on review reports 400 W × 410 D for the printer and approximately 720 total height closed or 930 open. Exact stacked bounds and operating clearance depend on which appendages and lid position are included. [Owner measurement][owner] · [Hands-on review][fr] |
| S1 build volume | **250 × 250 × 250** (X, Y, Z) | Official. Both slicer plate meshes are **264 × 276.001 × 0.700** in X, Y, Z, including the plate outline and tabs represented in the STL. These are model extents measured from the files, and the printable area is the published 250 mm square. [Anycubic manual, PDF p. 7][manual7] · [OrcaSlicer profile and assets][orca-dir] · [Anycubic Slicer Next profile and assets][ac-dir] |
| Kobra S1 alone, net | **Approx. 18 kg** | Official, also printed on the rear label. [Anycubic manual, PDF p. 7][manual7] · [Factory labels][rear] |
| ACE Pro alone, net | **Approx. 4.6 kg** | Official manual and product page. The photographed unit label specifies **4.65 kg**. [Anycubic manual, PDF p. 7][manual7] · [Anycubic ACE Pro product page][ace-product] · [Factory labels][rear] |
| Combo, net device sum | **Approx. 22.6 kg**, empty | Calculated from the two published net weights. Spools, cables and accessories add weight according to configuration. [Anycubic manual, PDF p. 7][manual7] |
| Shipping cartons, published order | **Combo 490 × 484 × 593, 25.9 kg**. **Printer alone 490 × 484 × 573, 20.2 kg**. | Reviewer-published shipping table, which leaves the carton axes unspecified. The review prose separately says about 32 kg for the boxed kit. TechRadar lists 20.2 kg for its S1 entry without a net/gross distinction. The ACE Pro ships inside the printer chamber in the original Combo. [3DWork specifications and unboxing][3dwork] · [TechRadar roundup][tech-weight] · [Anycubic manual, PDF p. 8][manual8] |
| Printer top-cover size lead | **Approx. 337 × 377 × 4**, reported by an owner when discussing a flat replacement pane. | Low confidence, single approximate owner measurement. Edges, corners, handle and dimensional axes remain unspecified. A community holder listing reports two lid variants, including a smooth-bottom early lid requiring a holder extended by 3 mm. Its contributing uploader reports a 25 mm screw-to-edge dimension for that version. [Owner measurement][lid-owner] · [Makeronline lid holder and profile notes][maker-lid] |

The **710 mm** height appears in both the manual and the owner’s closed-stack measurement. A reseller also publishes **724.5 mm**, which equals the two standalone nominal heights added together. The source gives no measurement procedure. Use the installed or measured figures for an assembled envelope and leave the precise height of the bare roof and touchscreen-dependent height unverified. [Anycubic manual][manual7] · [Owner measurement][owner] · [Slim 3D launch][slim]

## Stacking and filament path

| Feature | Evidence | Source and confidence |
| --- | --- | --- |
| Factory stack | ACE Pro sits directly on the printer’s installed top cover. In the front and rear pictures it is roughly centered left to right, inset from both sides and set behind the front controls. The printer’s top-cover handle and touchscreen remain in front of it. The rear tubing sockets sit near the back edge of the printer roof. Exact front setback and rear-face offset are unverified. | Official placement instruction. Relative alignment inferred from multiple photos. [Install ACE Pro, PDF pp. 12–13][manual12] · [Front photo][stack-front] · [Rear photo][rear] · [Elevated open-lid photo][ace-open] |
| Mounts and feet | The manual shows the unit placed loose on the lid and lists a temporary internal transport fixture. It specifies screws for the separate rear hub. Accessory risers and spacers lift the ACE Pro off the lid. The ACE Pro shell has a shallow lower base, and photos show a small gap under portions of it. Anycubic’s underside photo shows four black elongated pads near the base corners, with one peeled back to expose a screw. Exact pad dimensions and material are unverified. | Official setup and arrangement photographs. [Manual, PDF pp. 7–8 and 12][manual7] · [Elevated photo][ace-open] · [Anycubic underside service photo][ace-underside] · [Marek’s accessory riser][maker-riser] |
| Four ACE Pro PTFE tubes | Four milky translucent tubes leave the ACE Pro rear bottom center through blue-clip push fittings marked **4–3–2–1** left to right in the rear view. They loop down in a broad U and enter the **bottom** of the 4-in/1-out hub. The manual permits any tube-to-hub ordering on this unit. A hands-on reviewer reports each factory tube as **700 mm long, 2.5 mm ID**. | Official route and port labels, reviewer-reported tube measurements. The review rear photo uses the optional spool holder as a tube guide, which is the reviewer’s own routing. [Manual, PDF p. 13][manual13] · [Rear photo][rear] · [3D review][druck] · [Tube measurements][fr] |
| Hub, buffer and single tube | A dark vertical module screws to the **upper-left area of the printer’s rear face** with two M2.5 × 25 mm screws. The hub/anti-blocking assembly has four inputs at its lower end and one short PTFE output at its top. That output arcs upward and right into the horizontal rear entry slot just below the printer roof, then continues inside to the printhead. The attached rear module is the part reviews call the buffer. | Official install and service documentation, plus close-up photo. [Manual, PDF pp. 12–13][manual12] · [Anycubic hub service guide][hub] · [Hub close-up][hub-photo] |
| Signal cable and runout sensing | ACE signal cable runs from the printer’s rear 4-pin socket to a 6-pin connection at the ACE Pro’s rear-left. The anti-blocking assembly has a separate lead at the printer’s rear-left. The rear module senses filament presence/motion, and the ACE Pro and extruder have their own filament detection. | Official wiring and error guidance, reviewer teardown for detection hardware. [Manual, PDF pp. 5 and 12][manual12] · [Anycubic runout guidance][runout] · [Reviewer teardown][fr] |

## Exterior and visible hardware

| Feature | Evidence | Source and confidence |
| --- | --- | --- |
| Touchscreen active diagonal | **4.3 in (109.22 mm)**, capacitive, landscape. | Official diagonal and technology. The diagonal describes the active display. [Anycubic Kobra S1 product page][s1-product] · [Original Combo brochure][brochure] |
| Touchscreen location and shape | On the roof’s front-right corner, above the door and in front of the ACE Pro. Independent tilting panel with a gloss black, rounded-rectangle bezel, broad lower section, slim metallic gray surround and a horizontal hinge at its base. A reviewer reports a roughly **0–90°** range. Bezel dimensions and absolute mounting height are unverified. | Official position and tilt, photos for shape, reviewer-reported angle. [Anycubic component guide][intro] · [Factory exterior photographs, PDF pp. 1–3][fcc] · [Screen and lid close-up][top-photo] · [Hands-on review][fr] |
| Printer structure and color | Metal chassis with steel and some aluminum components. Painted/textured opaque side skins are molded plastic, and the rear cover is steel per a reviewer magnet check. Body and front surround read satin metallic graphite or silver-gray, with a warmer bronze cast under warm lighting. Rear panel and inner trim read charcoal. | Reviewer teardown and photo-based appearance. One reviewer identifies the side shells as ABS. No OEM paint code or side-panel resin designation was located. [Hands-on teardown][fr] · [Drucktipps review][druck] · [Factory exterior photographs][fcc] · [Front photo][stack-front] |
| Door and top panel material | Transparent **polycarbonate (PC)** front door and top cover. Photos show a smoked, glossy door and a lighter-looking smoked lid that remains visibly transparent. The side panels are opaque. | Reviewer material identification corroborated by a published specification table and photographs. An early regulatory manual calls the top piece cover glass and a reviewer uses plexiglas generically. Production reviews identify PC and show plastic fittings. [Tom’s Hardware hands-on][toms] · [3DWork spec table][3dwork] · [Early FCC manual, PDF p. 5][early] · [Factory photos][fcc] · [MacSources hands-on][mac] |
| Door hinges, handle, latch | Two left-edge hinges with the door opening out to the left. On the right, a small upright pill-shaped silver-gray pull projects on a dark mount and takes two screws. A magnetic closure is owner-reported. The bottom-center door wordmark is white/silver **ANYCUBIC KOBRA S1**. | Official removal guide and photographs for location, shape and branding. Owner report for magnet. A community stock-handle copy measures 20.0 × 55.0 × 15.056 across, along and through the model, respectively. This is an estimate from the STL, with no factory tolerances. [Anycubic front-door guide][door] · [Front view][stack-front] · [Open-door view][door-photo] · [Owner latch observation][magnet] · [Handle-copy source][stock-handle] |
| Printer top cover and handle | Lift-off cover with a horizontal rounded silver-gray pull near the middle of its front edge. The stock panel appears continuous, with no top-cover fan or grille visible. Removing or propping the cover vents the chamber. | Official access diagrams and reviewer visual observation. [Manual, PDF p. 8][manual8] · [Top-cover close-up][top-photo] · [The Gadgeteer hands-on][gadget] |
| Printer rear exhaust, filter and waste opening | A rectangular diagonal-slot exhaust grille sits toward rear-left, with a removable activated-carbon pouch behind a clip-in housing on the inner back wall. A second vent lies at lower rear-right. The waste chute is a small upright rectangular opening right of center, and the optional external spool mount attaches nearer the middle. Inside, a large black auxiliary blower sits on the right wall. | Official drawing/installation plus reviewer photos. [Manual, PDF pp. 5 and 14][manual14] · [Rear view][rear] · [Tom’s Hardware hands-on][toms] |
| Printer power, ports and feet | Rear lower-left IEC inlet and red I/O rocker. ACE signal and anti-blocking sockets are higher on the rear-left. USB-A is high on the printer’s right side near its front. Four small, round dark feet or pads sit in the corners underneath. | Manual and regulatory photos. Foot material and diameter unverified. [Manual, PDF p. 5][manual5] · [Factory photographs, PDF pp. 2–4][fcc] · [Right-side photo][side-photo] |
| Chamber illumination | Internal LED bar high at the front behind a translucent diffuser. Stock light appears cool white in the lit photograph. Exact color temperature is unverified. | Official light-bar service entry, reviewer teardown for location and diffuser, photo inference for color. [Anycubic light-bar guide][light] · [Hands-on teardown][fr] · [Illuminated front photo][druck-front] |
| ACE Pro shell, lid and branding | Dark graphite molded-looking plastic housing with a satin finish. Sculpted transparent smoke-gray lid, with a long rear horizontal hinge and a centered silver-looking slide latch. The front-right legend reads **ANYCUBIC ACE** in white and **PRO** in orange. Four narrow channel indicators are set along the front strip. The original S1 Combo lid has an internal spool-guide insert visible through the cover. | Official drawings for latch/hinge and four bays. Photos and teardown establish appearance and insert. Exact polymer grades, tint and pigment codes unverified. [ACE Pro, manual PDF p. 6][manual6] · [Close front photo][druck-front] · [Open lid photo][ace-open] · [ACE Pro teardown][fr] |
| ACE Pro rear | Rear-left signal panel, small diagonal-slot vent near lower middle-left, four numbered connectors along the lower middle, and black I/O rocker beside the IEC inlet at rear-right. The box has its own mains lead in addition to the printer’s. | Official overview and photographed production unit. [Manual, PDF pp. 6 and 13][manual6] · [Rear view][rear] |

## Downloaded CAD and slicer assets

The two slicer directories include the project license, the machine manifest, the plate STL, the plate-texture SVG and the printer-cover PNG. The PNG is a two-dimensional printer image. The two plate meshes have matching bounding boxes and different tessellation. Printables metadata in `sources/` contains each downloaded file’s direct CDN URL. Community files supply geometry for the indicated parts and interfaces, with accuracy dependent on the author’s source measurements.

| Folder under `cad/` | Downloaded model files and what they represent | License and provenance |
| --- | --- | --- |
| `orcaslicer/` | `Anycubic Kobra S1_buildplate_model.stl` (464 facets), `Anycubic Kobra S1_buildplate_texture.svg`, `Anycubic Kobra S1_cover.png`, `Anycubic Kobra S1.json` and `LICENSE.txt`. | AGPL-3.0 project license. [OrcaSlicer assets][orca-dir] · [Machine profile][orca-profile] · [License][orca-license] |
| `anycubic-slicer-next/` | `Anycubic Kobra S1_buildplate_model.stl` (8,008 facets), `Anycubic Kobra S1_buildplate_texture.svg`, `Anycubic Kobra S1_cover.png`, `Anycubic Kobra S1.json` and `LICENSE.txt`. | AGPL-3.0 project license. [Anycubic Slicer Next assets][ac-dir] · [Machine profile][ac-profile] · [License][ac-license] |
| `printables-s1-stock-handle-copy/` | `kobra s1 handle original.stl`. Author’s copy of the original door/lid pull, measured here at **20.0 × 55.0 × 15.056** in mesh axes. | Zombie crappie, [CC0][cc0] per listing. [Model and license][stock-handle] |
| `printables-s1-door-handle/` | `Door Handle Kobra S1.step` and `Door Handle Kobra S1.stl`. Ergonomic replacement using the stock screw locations. | AWT Works, [CC BY 4.0][ccby]. [Model and license][door-handle] |
| `printables-s1-top-lid-holder/` | `KS1_Lid_Holder_short v3.step` and `KS1_Lid_Holder_short v3.stl`. Hinged accessory indexing off the existing lid handle and screws. Author reports about 20 mm of open-lid lift and specifies the splined lid variant. | djos_1475, [CC BY 4.0][ccby]. [Model and license][lid-holder] |
| `printables-ace-pro-stock-lid-insert/` | `aceprolid_original.3mf`. Author’s reconstruction of the original two-screw spool-guide insert inside the S1 Combo’s ACE Pro lid. Its internal mesh is **282.7 × 95.35 × 75.001** in file axes. | FlueRian, [CC BY 4.0][ccby]. [Model and license][ace-insert] |
| `printables-ace-pro-lid-holder/` | `ace lid holder left.stl` and `ace lid holder right.stl`. Mirrored accessories that prop the ACE Pro lid open. | Vedran, [CC BY 4.0][ccby]. [Model and license][ace-lid] |
| `printables-ace-pro-filament-roller/` | `AceProRollerBearing.stl`. Aftermarket spool support roller with bearing recesses. Author reports slightly increased diameter relative to the stock roller. | TheRealJonno, [CC BY 4.0][ccby]. [Model and license][ace-roller] |
| `printables-ace-pro-rear-panel-holder/` | `pojemnik na krzemionkę tył ace pro (2).3mf` and `pojemnik na krzemionkę tył ace pro (4).stl`. Desiccant tray accessory mounting against the rear wall of the ACE Pro door. | Przemekgda86, [CC BY 4.0][ccby]. [Model and license][ace-container] |

### Leads without a usable open-license download

| Find | What is available | Source |
| --- | --- | --- |
| Official full-assembly CAD | The original Anycubic Download Center lists manuals, slicer, firmware and a paper-reel model. The official brochure includes an exploded printer illustration. No OEM printer or ACE Pro assembly mesh was found. | [Anycubic Download Center][wiki] · [Combo brochure][brochure] |
| Makeronline speaker miniature | A Makeronline-published stylized Bluetooth-speaker enclosure based on the printer’s appearance. The listed 11 STLs include framework, backboard, bottom shell, button, speaker parts, front/side plates, signs and top. Useful visual lead only. Listing is **CC BY-NC-ND 4.0** and the raw download requires an account. | [Makeronline speaker listing][speaker] |
| Printables and Thingiverse factory-fit riser leads | JLarkEE’s riser shows how its design interfaces with both housings. The author’s Printables listing is **CC BY-NC**, and the author’s Thingiverse/Thangs descriptions mention additional design files. The reinforced Printables remix also lists paired left/right STEP and STL files under **CC BY-NC**. | [Original riser on Printables][jl] · [Original on Thingiverse][thing] · [Author’s Thangs listing][thangs] · [Reinforced STEP remix][reinforced] |
| Public-domain riser with published dimensions | Marek Kozicki’s Makeronline riser is explicitly **CC0**. It specifies two **384 mm** and two **200 mm** rods, **10 mm** in diameter, and four printed supports. Listed STL/3MF assets returned an authentication error for anonymous downloads. These dimensions describe the accessory. | [Marek Kozicki riser][maker-riser] |
| Door hinge seal, top mounts and rear accessories | Taable’s hinge seal documents a fitted interface and pin changes, under **CC BY-NC-SA**. The MakerWorld ACE Pro riser and vented top riser are aftermarket. Cults lists paid risers and a rear waste/exhaust adapter in STEP. | [Printables hinge seal][hinge-seal] · [MakerWorld ACE riser][mw-ace] · [MakerWorld vented riser][mw-vent] · [Cults exhaust adapter][cults] · [Cults riser][cults-riser] |
| ACE Pro tube-guide remix | The Printables uploader marks the STEP/STL remix as public domain and links the original Makeronline guide, which is **CC BY-NC-SA 4.0**. The upstream restrictions make the remix unsuitable for the open-license download set. | [Printables remix][guide-remix] · [Makeronline original and license][guide-upstream] |
| Firmware and GitHub | The scanned public default-branch trees of Rinkhals, Rinkhals Apps, vanilla-klipper-swu and ACEPRO had firmware, profiles and application assets but no relevant mechanical CAD. The two slicer repos provided the plate and image assets above. | [Rinkhals][rink] · [Rinkhals Apps][rink-apps] · [vanilla-klipper-swu][klipper] · [ACEPRO][acegit] |
| GrabCAD and Sketchfab | No relevant documented full assembly surfaced for either unit. Sketchfab surfaced a generative model of the S1 extruder/hotend, with no verified dimensional accuracy or open download for this task. | [GrabCAD Kobra S1 search][grabcad] · [Sketchfab hotend][sketchfab] |

## Saved primary and photographic references

| Local file | Source |
| --- | --- |
| `sources/anycubic-kobra-s1-ace-pro-combo-manual-en-v1.3.pdf` | [Anycubic original Combo manual][manual] |
| `sources/anycubic-ace-pro-original-manual-en.pdf` | [Anycubic original ACE Pro manual, manufacturer publication mirrored on Amazon][ace-manual] |
| `sources/anycubic-kobra-s1-combo-brochure.pdf` | [Original Anycubic Combo brochure, distributor mirror][brochure] |
| `sources/fcc-s1-external-2024.pdf` and `sources/fcc-s1-external-2025.pdf` | [2024 exterior exhibit][fcc24] · [2025 exterior exhibit][fcc] |
| `sources/3dnatives-combo-front.jpg`, `sources/3dnatives-ace-pro-open.jpg`, `sources/3dnatives-s1-door-open.jpg` | [Front][stack-front] · [ACE Pro open][ace-open] · [Printer door open][door-photo] |
| `sources/drucktipps-combo-front.jpg`, `sources/drucktipps-combo-rear.jpg`, `sources/drucktipps-s1-right-side.jpg` | [Illuminated front and branding][druck-front] · [Rear, both factory labels and routing][rear] · [USB port and screen tilt][side-photo] |
| `sources/anycubic-ace-pro-underside.png` | [Anycubic ACE Pro underside service photo][ace-underside] |
| `sources/gadgeteer-kobra-s1-top.jpg`, `sources/gadgeteer-kobra-s1-combo-rear.jpg` | [Top-cover handle and screen bezel][top-photo] · [Rear hub close-up][hub-photo] |

[manual]: https://wiki.anycubic.com/kobra-s1/anycubic_kobra_s1_combo_user_manual-en-v1.3.pdf
[manual5]: https://wiki.anycubic.com/kobra-s1/anycubic_kobra_s1_combo_user_manual-en-v1.3.pdf#page=5
[manual6]: https://wiki.anycubic.com/kobra-s1/anycubic_kobra_s1_combo_user_manual-en-v1.3.pdf#page=6
[manual7]: https://wiki.anycubic.com/kobra-s1/anycubic_kobra_s1_combo_user_manual-en-v1.3.pdf#page=7
[manual8]: https://wiki.anycubic.com/kobra-s1/anycubic_kobra_s1_combo_user_manual-en-v1.3.pdf#page=8
[manual12]: https://wiki.anycubic.com/kobra-s1/anycubic_kobra_s1_combo_user_manual-en-v1.3.pdf#page=12
[manual13]: https://wiki.anycubic.com/kobra-s1/anycubic_kobra_s1_combo_user_manual-en-v1.3.pdf#page=13
[manual14]: https://wiki.anycubic.com/kobra-s1/anycubic_kobra_s1_combo_user_manual-en-v1.3.pdf#page=14
[ace-manual]: https://m.media-amazon.com/images/I/B18K-KrZUGL.pdf
[brochure]: https://pd.wrkdm.com/Anycubic/600424440001_en.pdf
[ace-product]: https://store.anycubic.com/products/anycubic-ace-pro?variant=47375759966370
[s1-product]: https://us.anycubic3d.com/products/kobra-s1
[faq]: https://wiki.anycubic.com/zh/fdm-3d-printer/kobra-s1-combo/faq
[wiki]: https://wiki.anycubic.com/en/fdm-3d-printer/kobra-s1-combo
[intro]: https://wiki.anycubic.com/en/fdm-3d-printer/kobra-s1-combo/introduction
[hub]: https://wiki.anycubic.com/en/fdm-3d-printer/kobra-s1-combo/four-in-one-out-replacement-guide
[ace-underside]: https://wiki.anycubic.com/en/fdm-3d-printer/kobra-s1/ace-pro-blocking
[runout]: https://wiki.anycubic.com/pt/error-codes/10107-code/s1
[light]: https://wiki.anycubic.com/zh/fdm-3d-printer/kobra-s1-combo/light-bar-replacement-guide
[door]: https://wiki.anycubic.com/zh/fdm-3d-printer/kobra-s1-combo/glass-door
[early]: https://fccid.io/m/41d51dbaff8234d54609d04ac5def663cff7350ae6d07b23023655de004fe595.pdf#page=5
[fcc24]: https://fccid.io/2AXYK-S1/External-Photos/External-photos-7776337.pdf
[fcc]: https://fccid.io/2BOQB-S1/External-Photos/External-photos-8457423.pdf
[ldlc]: https://www.ldlc.com/en/product/PB00675802.html
[owner]: https://www.reddit.com/r/AnycubicKobraS1/comments/1kj76ta/full_dimensions_of_the_anycubic_kobra_s1_combo/
[lid-owner]: https://www.reddit.com/r/AnycubicKobraS1/comments/1j1vk86/glas_deckel_und_t%C3%BCr_ersetzen/
[magnet]: https://www.reddit.com/r/AnycubicKobraS1/comments/1j542j8/
[fr]: https://www.lesimprimantes3d.fr/anycubic-kobra-s1-combo-le-test-detaille-20250502/
[3dwork]: https://3dwork.io/en/anycubic-kobra-s1-combo-review/
[toms]: https://www.tomshardware.com/3d-printing/anycubic-kobra-s1-review
[mac]: https://macsources.com/anycubic-kobra-s1-combo-3d-printer-review/
[gadget]: https://the-gadgeteer.com/2025/07/16/anycubic-kobra-s1-3d-printer-combo-review-punching-above-its-price-point/
[druck]: https://drucktipps3d.de/anycubic-kobra-s1-combo/
[tech-weight]: https://www.techradar.com/pro/best-hobby-3d-printer-of-2025-i-tested-out-all-the-best-3d-printers
[slim]: https://www.youtube.com/watch?v=3cL8664vAew
[stack-front]: https://www.3dnatives.com/wp-content/uploads/2025/05/Printer-front.jpg
[ace-open]: https://www.3dnatives.com/wp-content/uploads/2025/05/ACE-Pro-loading-filament.jpg
[door-photo]: https://www.3dnatives.com/wp-content/uploads/2025/05/Printer-front-open.jpg
[druck-front]: https://drucktipps3d.de/wp-content/uploads/2025/01/IMG_5129-scaled.jpg
[rear]: https://drucktipps3d.de/wp-content/uploads/2025/01/IMG_5115-scaled.jpg
[side-photo]: https://drucktipps3d.de/wp-content/uploads/2025/01/IMG_5096-800x1024.jpg
[hub-photo]: https://the-gadgeteer.com/wp-content/uploads/2025/06/anycubic-kobraS1-23-800x800.jpg
[top-photo]: https://the-gadgeteer.com/wp-content/uploads/2025/06/anycubic-kobraS1-10-800x800.jpg
[orca-dir]: https://github.com/OrcaSlicer/OrcaSlicer/tree/main/resources/profiles/Anycubic
[orca-profile]: https://github.com/OrcaSlicer/OrcaSlicer/blob/main/resources/profiles/Anycubic/machine/Anycubic%20Kobra%20S1.json
[orca-license]: https://github.com/OrcaSlicer/OrcaSlicer/blob/main/LICENSE.txt
[ac-dir]: https://github.com/ANYCUBIC-3D/AnycubicSlicerNext/tree/main/resources/profiles/Anycubic
[ac-profile]: https://github.com/ANYCUBIC-3D/AnycubicSlicerNext/blob/main/resources/profiles/Anycubic/machine/Anycubic%20Kobra%20S1.json
[ac-license]: https://github.com/ANYCUBIC-3D/AnycubicSlicerNext/blob/main/LICENSE.txt
[ccby]: https://creativecommons.org/licenses/by/4.0/
[cc0]: https://creativecommons.org/publicdomain/zero/1.0/
[stock-handle]: https://www.printables.com/model/1355530-anycubic-kobra-s1-door-and-lid-handle
[door-handle]: https://www.printables.com/model/1556402
[lid-holder]: https://www.printables.com/model/1409506-anycubic-kobra-s1-low-profile-top-lid-holder
[ace-insert]: https://www.printables.com/model/1361406-anycubic-ace-pro-filament-guide
[ace-lid]: https://www.printables.com/model/1548481
[ace-roller]: https://www.printables.com/model/1272848
[ace-container]: https://www.printables.com/model/1435129
[maker-lid]: https://www.makeronline.com/en/model/Kobra%20S1%20Lid%20Holder/180110.html
[maker-riser]: https://www.makeronline.com/en/model/Kobra%20S1%20Ace%20Pro%20Riser/182999.html
[speaker]: https://www.makeronline.com/en/model/Anycubic%20Kobra%20S1%20Combo%20Speaker%20Kit%20Model/143150.html
[jl]: https://www.printables.com/model/1281048
[thing]: https://www.thingiverse.com/thing:7015573
[thangs]: https://thangs.com/designer/JLarkEE/3d-model/Kobra%20S1%20Ace%20Pro%20Riser-1325043
[reinforced]: https://www.printables.com/model/1501935-kobra-s1-ace-pro-riser-reinforced
[hinge-seal]: https://www.printables.com/model/1247519-anycubic-kobra-s1-door-hinge-seal
[mw-ace]: https://makerworld.com/en/models/1663308
[mw-vent]: https://makerworld.com/en/models/1154251
[cults]: https://cults3d.com/en/3d-model/tool/anycubic-kobra-s1-exhaust-and-poop-chute-combo
[cults-riser]: https://cults3d.com/en/3d-model/tool/kobra-s1-dual-ace-pro-riser
[guide-remix]: https://www.printables.com/model/1740078
[guide-upstream]: https://makeronline.com/en/model/ACE%20Pro%20PTFE%20%2F%20Bowden%20Tube%20Secure%20Guide%20(for%20Filament%20Guide%20Models)%20rev13/220376.html?trackModuleType=6
[rink]: https://github.com/rinkhals-community/Rinkhals
[rink-apps]: https://github.com/rinkhals-community/Rinkhals.Apps
[klipper]: https://github.com/Kobra-S1/vanilla-klipper-swu
[acegit]: https://github.com/Kobra-S1/ACEPRO
[grabcad]: https://grabcad.com/library?query=anycubic%20kobra%20s1
[sketchfab]: https://sketchfab.com/3d-models/anycubic-kobra-s1-extruder-hotend-babc0b85ce2e43b1817bcdbf6f12e108
