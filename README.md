# AutoZombie

AutoZombie on Windowsi töölauarakendus, mis aitab BlueStacksis jooksvas *Last War: Survivalis* leida kaardilt kuldseid zombisid ja jälgida meeskondade marsse. Eesmärk on vähendada korduvat kaardi läbivaatamist ja käsitsi kontrollimist, kas sihtmärk on vaba ning meeskond jõuab sinna sobiva ajaga.

Rakendus on mõeldud Last Wari mängijatele, kes kasutavad Windowsis BlueStacksi ja tahavad kaardijahti automatiseerida või salvestatud piltidel kontrollida, kuidas agent otsuseid teeb.

## Funktsioonid

- **Ekraanipiltide kogumine.** Vali BlueStacksi seade, salvesta mänguvaade PNG-failina või ava varem salvestatud pilt.
- **Kuldsete zombide otsing.** Vaata maailmakaardil tuvastatud kandidaate ja kontrolli, millised sihtmärgid jäeti vahele.
- **Meeskondade valik.** Jälgi kuni nelja meeskonna olekut, sea marsiajale piir ja kinnita saadetud rünnak marsijärjekorrast.
- **Rally’d.** Kasuta Zombie Bossi rally’ga liitumiseks vaba kohta ja sobivat meeskonda. Rally vaadete tuvastust saab õpetada ja hinnata märgistatud ekraanipiltidega.
- **Jahi simulatsioon.** Analüüsi üksikut pilti või taasesita pildiseeriat, et näha tuvastatud olekut, järgmist sammu ja otsuse põhjust. Simulatsioon töötab mängule sisendit saatmata.
- **Sessiooni juhtimine ja logid.** Vali jahi- või rally-režiim, määra ajapiir ning vaata logis kinnitatud tegevusi, vahelejätmisi ja katkestusi.

Praeguses prototüübis on olemas pildianalüüs, simulatsioon ja eraldi mängusisendit saatev agent. Toetatud lähtekoht on BlueStacksi 720 × 1280 mänguvaade. Golden Zombie rally kaardi tuvastus ja jahi töökindlus pikemas sessioonis vajavad veel kontrolli.

## Tehniline ülesehitus

- **Python ja Tkinter** töölaua, käsurea ja töövoogude jaoks.
- **BlueStacks ja Android Debug Bridge (ADB)** emulaatori leidmiseks, kaadrite lugemiseks ja taustarežiimis sisendi saatmiseks.
- **OpenCV, Pillow ja NumPy** pildimallide võrdlemiseks, piltide kuvamiseks ja ekraanivaadete kohaliku mudeli jaoks.
- **JSON ja JSONL** sessiooni seadistuste ning sündmuslogide jaoks.
- **PowerShell ja `unittest`** paigalduse ja automaattestide jaoks.

Pildianalüüs, otsustusloogika ja emulaatorile sisendi saatmine on eraldi. Sama ekraaniseeriaga saab tuvastust ja otsuseid kontrollida ka ilma emulaatorita.

## Arendusplaan

1. Fikseeri toetatud mänguvaade ja kogu näidised maailmakaardist, sihtmärgi infost, meeskonnavalikust, marsijärjekorrast ja rally’st. Lisa segiajamise näited, näiteks kullakaevandus ja hõivatud sihtmärk.
2. Kalibreeri pildimallid ning kontrolli vaadete, sihtmärkide ja marsiaegade tuvastust eraldi läbimängudest pärit hindamispiltidel.
3. Taasesita jahi- ja rally-töövood salvestatud kaadritel. Kata testidega vale vaade, aegunud kaader, korduv käsk, ootamatu hüpikaken ja ADB ühenduse katkemine.
4. Katseta toetatud BlueStacksi seadistuses jahi- ja rally-režiimi eraldi. Võrdle saadetud käske ekraanil kinnitatud tulemustega ja kontrolli katkestamist.
5. Korda töökindluse kontrolli pikemas sessioonis ning kirjelda toetatud seadistust, käivitamist ja teadaolevaid piiranguid.

## Väljalaske kriteeriumid

- Rakendus käivitub uues Windowsi keskkonnas juhendi järgi ja salvestab kasutaja valitud BlueStacksi seadmest 720 × 1280 PNG-pildi.
- Vähemalt 95% sõltumatu hindamiskogumi toetatud ekraanivaadetest liigitatakse õigesti. Hindamiskogumi tavalisi zombisid, kullakaevandusi ega hõivatud sihtmärke rünnakuks ei pakuta.
- Salvestatud pildiseeria taasesitus kuvab järgmise sammu ja selle põhjuse ning saadab emulaatorile null sisendkäsku.
- Jälgitavas seadmekatses vastab igale kinnitatud rünnakule sama meeskonna uus väljuv marss. Kinnitamata March-käsku ei korrata ja rally’ga liitutakse ainult siis, kui koht on vaba ning meeskond vastab seadistatud marsipiirile.
- Ühenduse katkemise või ebaselge ekraanioleku korral peatub tegevuste saatmine kuni värske sobiva kaadrini. Kasutaja katkestus lõpetab sessiooni ja logi näitab lõpetamise põhjust.
- Automaattestid läbivad ning seadmekatse tulemused ja teadaolevad piirangud on dokumenteeritud.

## Käivitamine

64-bitises Windowsis ava `dist\AutoZombie.exe` topeltklõpsuga. EXE sisaldab Pythonit, pildimalle ja vaikeseadeid. Rakendus leiab BlueStacksi tavalisest paigalduskaustast `HD-Adb.exe`. Emulaatoris peab ADB olema sisse lülitatud.

Esmakäivitusel luuakse kasutajakaust `%LOCALAPPDATA%\AutoZombie`. Seal on mallid ja seadistusfailid, sinna salvestatakse ka uued pildid, mudelid ning logid. Olemasolev seadistus säilib järgmistel käivitustel. Lähtekoodist käivitatud versiooni varasemad failid jäävad projekti kausta.

EXE uuesti ehitamiseks käivita projekti juurkaustas järgmine käsk.

```powershell
powershell -ExecutionPolicy Bypass -File .\Build-AutoZombie.ps1
```

### Lähtekoodist käivitamine

Selles arvutis on sõltuvused paigaldatud projekti `.venv` keskkonda.
Ava **Start-AutoZombie.cmd** topeltklõpsuga.

Uues arvutis on vaja Python 3.11 või uuemat koos Tkinteriga. Käivita PowerShellis:

```powershell
cd C:\Users\Kätlin\Documents\AutoZombie
powershell -ExecutionPolicy Bypass -File .\Setup-AutoZombie.ps1
.\Start-AutoZombie.cmd
```

## BlueStacksi ühendamine

1. Ava BlueStacks ja Last War.
2. Lülita BlueStacksis sisse **Settings → Advanced → Android Debug Bridge**.
3. Vajuta AutoZombie aknas **Leia seadmed** ja vali õige seadme ID loendist.
4. Vajuta **Võta ekraanipilt**. Pilt salvestatakse `data/captures/` kausta.

Rakendus otsib `HD-Adb.exe` faili BlueStacksi tavalisest paigalduskaustast.
Vajadusel kasuta nuppu **Vali fail…**. Ühendamata või offline seadmega
pilti ei tehta; seadet ei valita automaatselt ka ühe leitud seadme korral.
Kui loend on tühi, kontrolli ADB lülitit ja käivita BlueStacks uuesti.

[BlueStacksi ametlik ADB juhend](https://support.bluestacks.com/hc/en-us/articles/23925869130381-How-to-enable-Android-Debug-Bridge-on-BlueStacks-5)

## Esimese tuvastuse katsetamine

1. Võta ekraanipilt või vali **Ava pilt…**.
2. Tõmba hiirega ristkülik eristuva ikooni või muu tuvastatava elemendi ümber.
3. Kontrolli paremal malli eelvaadet. Vajuta **Salvesta valik malliks…**, anna mallile
   nimi ja kinnita. Mall salvestatakse `assets/templates/` kausta; PNG kõrvale luuakse
   vajalik JSON metaandmefail. Olemasoleva malli ülekirjutamine vajab kinnitamist.
4. Ava teine sama eraldusvõime ja suumiga pilt ning vajuta **Analüüsi**.
5. Rohelised ristkülikud näitavad leitud visuaalseid kandidaate. Võrdle positiivsete
   ja negatiivsete piltidega, enne kui muudad vaikimisi lävendit 0.90.

Mallide vaikekaust on `assets/templates/`. Malli taasavamisel kasuta **Ava mall…**;
PNG ja sama nimega JSON peavad asuma kõrvuti. Ekraanipildid jäävad arvutisse;
pilveteenuseid ei kasutata. Analüüsi kokkuvõtted asuvad `runs/analysis.jsonl` failis.
Piltide piir on 100 faili ja logi piir ligikaudu 5 MB; täitumisel tuleb failid ise
arhiveerida. Rakendus ei kustuta pilte automaatselt.

Praegune tuvastus on ainult mallivõrdlus fikseeritud skaalal. Skoor ei ole
tõenäosus ning mallivaste ei tõesta, et sihtmärk on Golden Zombie või sobib rünnakuks.
OCR, zombitaseme ja stamina arvuline kontroll ning päris rünnakute juhtimine on
järgmised arendusetapid. Klikkideta töövoog on kirjeldatud jaotises „Rünnaku simulatsioon“.

## Golden Zombie rally’de õpetamine

Kaardijahi simulatsiooni juhend on järgmises jaotises „Rünnaku simulatsioon“.

Ava põhiaknas **Rally’de õpetamine…**. Õpetamise ulatus on ainult Golden Zombie
rally’d; muud rally’d märgitakse vahelejäetavateks näideteks.

1. Vali **Õpe** ning vajuta **Alusta uut seanssi**.
2. Vali tegelik ekraanietapp: rally’de loend, Golden Zombie info, muu rally,
   meeskonna valik, kinnitatud liitumine, blokeeritud liitumine või muu vaade.
3. Vajuta **Salvesta värske näide seadmest**. Õige seadme ID peab olema põhiaknas valitud.
   Alternatiivina ava salvestatud pilt põhiaknas ja kasuta **Salvesta põhiakna pilt**.
4. Tee mängus tegevused ise ning salvesta eri etappide kohta erinevaid näiteid.
   Soovituslikult kogu vähemalt 10–20 mitmekesist pilti iga etapi kohta; tehniline
   alampiir on 2 pilti iga õpetatava etapi kohta ja vähemalt 2 eri etappi.
5. Tee eraldi uus käsitsi läbimäng: vali **Hindamine**, alusta uut seanssi ja
   märgista selle pildid. Sama läbimängu naaberkaadreid ära jaga õppeks ja hindamiseks.
6. Vajuta **Õpeta ja hinda**. Mudel ja JSON aruanne salvestatakse `data/models/` kausta.
7. Võta põhiaknasse uus pilt ning kasuta **Tuvasta põhiakna etapp**.

Õppimine kasutab sama tunnuste komplekti kui ekraanivaadete mudel (ühtlustatud maastik
+ marsijärjekorra paneel) ja mitmeklassilist ridge-regressiooni arvuti protsessoril.
See on kohalik visuaalne mudel, mitte LLM-i treenimine. Liiga erineva või
mitmetähendusliku pildi vastus on „Muu vaade / laadimine“.

13.11.2026 vaadati olemasolevad 28 pilti käsitsi üle ja 9 märgendit parandati
(algne fail: `data/rally/samples.original.jsonl`). Tulemus eraldi hindamisseansis: 3/4,
neljandal jättis mudel vastuse andmata. „Rally info“ etapil on vaid 1 õppepilt
(aruandes `weak_labels`), „muu rally“ ja „blokeeritud“ etapil pole ühtegi.
Kasutaja lubas liitumise sihtmärkideks nii Golden Zombie kui ka **Zombie Boss** rally’d.
Liitumise reegel (`configs/rally.json`): liitub ainult baasis olev meeskond või meeskond,
kelle marss on ≤ 10 s. `autozombie/rally_join.py` loeb meeskonna valiku aknast valitud meeskonna,
olekud (zzz / ↩ / ✕) ja marsi aja; kui valitud meeskond reeglile ei vasta, pakub see baasis olevat.
Mallid ja testpildid (anonüümitud) on `assets/rally/` ja `tests/fixtures/rally/` kaustades.
Mallid on tehtud samadest piltidest, millel testid käivad – uutel piltidel tuleb kontrolli korrata.
Stamina aknas tõusis pärast 100 stamina ostu hind 500 → 1 000; see ost pole lubatud.

Ekraanietapi tuvastus ei tuvasta veel sihtmärgi taset, vabu kohti, staminat ega
meeskonna sobivust. Automaatseid liitumisi ei tehta. Neid tingimusi ja tegelikku
ekraanivoogu tuleb enne tegevuste juhtimise lisamist eraldi kontrollida.

Näited on `data/rally/` kaustas, jaotus fikseeritakse seansi alustamisel.
Identseid pilte ei saa uuesti lisada ega hindamisse kopeerida. Piir on 500 pilti;
automaatselt midagi ei kustutata. Aruanne näitab õpetatud etappe ja hindamistulemust;
puuduvate etappidega või väheste näidetega tulemus ei tõenda üldist töökindlust.

## Rünnaku simulatsioon

Ava **Rünnaku simulatsioon…**. See töövoog kasutab automaatselt
`assets/workflow/` kausta tuletatud väikseid malle; üksikut malli pole vaja valida.

1. Ava põhiaknas pilt või vali ühendatud BlueStacksi seadme ID.
2. Vali simulatsiooniaknas meeskond 1–4.
3. Vajuta **Analüüsi põhiakna pilti** või **Loe seadmest ja analüüsi**.
4. Vaata tuvastatud ekraani, meeskondade olekuid, kavandatud järgmist sammu
   ja enne saatmist veel vajalikke kontrolle.
5. Tee mängus järgmine samm ise, siis analüüsi uut pilti. Kui alustad teise
   koha pealt või pildiseerias on samme puudu, vajuta **Alusta uut simulatsiooni**.

**Kontrolli salvestatud pildiseeriat** analüüsib `data/captures/` PNG-pilte
failinimede järjekorras ning kirjutab `runs/workflow/replay.json` faili.
Viimane üksikvaatlus on `runs/workflow/last-observation.json` failis.
Salvestatud seerias võib olla puuduvaid samme; see ei ole sõltumatu kvaliteedihinnang.

Toetatud vaated on maailmakaart, sihtmärgi info, meeskonna valik, staminaaken,
väljunud marss ja tagasipöördumine. Vaba/zzz, mõõkade ja tagasipöördumise ikoonid
tuvastatakse eraldi meeskonnaportreedest. Hõivatud eelistatud meeskonna puhul
pakutakse ootamist, mitte teise meeskonna saatmist või stamina ostmist.

Sama kaader ei vii simulatsiooni sammu edasi. Ootamatu vaadete järjekord
peatab selle seansi kuni uue simulatsiooni alustamiseni. Tagasipöördumist
ei käsitleta valmisoleku ega võidu kinnitusena.

**Simulatsioon ei saada ühtegi puudutust, rünnakut, ostu ega esemekasutust.**
Toetatud on praegu 720 × 1280 pilt ja näidetes kasutatud paigutus ning suum.
Sihtmärgi tüübi/taseme, stamina, hinna ja tegelikult valitud meeskonna kontroll
on veel lisamata. Seetõttu jääb ka äratuntud March-nupu puhul saatmine blokeerituks.
Praegused zombimallid ei kata kõiki animatsioone ja taustu. Välja suumitud
maailmakaardil tuvastatakse eraldi oranži koljuga kandidaate, kontrollides
ka värvi. Punaseid koljusid selle kandidaaditüübiga ei samastata. Tasemenumber
ei kuulu ikoonimalli ning selle lubatavus vajab endiselt eraldi kontrolli.

### Õpitud ekraanivaadete mudel

Lisaks mallidele hindab vaadet kohalikult treenitud mudel (`data/models/screens.npz`).
Märgistatud pildid ja õppe/hindamise jaotus on `data/screen-training/labels.json`
failis; sama läbimängu pilte ei panda korraga õppesse ja hindamisse.
Mudel kasutab vähendatud ekraanipilti, mille maastikuvärv on ühtlustatud, ning
marsijärjekorra paneeli olekurida („Returning“ vs mängija nimi) ja loendurit (0/4 vs 1/4).
Simulatsiooniaken näitab, kas mudeli ja mallide hinnangud ühtivad.

Uuesti treenimine pärast uute piltide märgistamist:

```powershell
.\.venv\Scripts\python.exe -m autozombie --train-screens
```

Praegune tulemus (feature v3): eraldi hindamisläbimängudes 15/15 ja läbimängupõhises
ristvalideerimises 41/45. Tunnuste variant valiti samade väikeste kogumite põhjal,
seega on need numbrid optimistlikud. Klassidel „map“, „map_overview“ ja „unknown“
eraldi hindamispilte veel pole. Mudeli hinnang on ainult nõuandev ega luba ühtegi tegevust.

Simulatsiooni saab avada ka käsurealt:

```powershell
.\.venv\Scripts\python.exe -m autozombie --workflow
```

## Agent: Golden Zombie jaht, rally'd või mõlemad

**Agent saadab päris klikke mängu.** Mängu tingimused keelavad automaatika; konto risk on kasutaja otsus.

```powershell
.\.venv\Scripts\python.exe -m autozombie --agent --mode both --serial emulator-5554 --minutes 120 --max-attacks 10
```

Režiimid (`--mode`): `goldies` – ainult Golden Zombie jaht, `rallies` – ainult rally'ga liitumine,
`both` – rally'd eelisjärjekorras, muul ajal jaht. Kõigis režiimides vajutatakse liitlaste abinuppu
(käepigistus) kohe, kui see ilmub.

Rally’dega liitumiste arv on vaikimisi piiramatu. `--max-joins unlimited` valib sama
käitumise ja positiivne täisarv seab soovi korral liitumiste arvupiiri. `rallies` ja `both` töötavad vaikimisi 120 minutit. `--minutes` lubatud vahemik on 120–360 minutit (`goldies` kuni 360).

Kasutaja soovi järgi on rünnakute arv vaikimisi piiramatu. Selgesõnaliselt saab
selle valida `--max-attacks unlimited`; arv `0` lülitab jahi välja ning 1–100
piirab saadetud March-käskude arvu. Kinnitatud rünnakute arvu näitab logi eraldi.
Sessiooni ajapiir, stamina lisamiste piir ja
katkestuskontrollid kehtivad ka piiramatu rünnakute arvu korral.

- **Rally:** kaardi punasele rally ikoonile vajutatakse ainult siis, kui selle juures on numbrimärk
  (uus rally). Liitutakse Zombie Bossi rally'ga alati **neljanda koha** kaudu ja ainult baasis oleva
  või ≤ 10 s marsiga meeskonnaga (`configs/rally.json`).
- **Jaht:** [MyStyle](MY_STYLE.md).
- **Aken:** klikid kohanduvad BlueStacksi mängualaga nii tavalises, maksimeeritud kui ka täisekraani
  aknas (mustade servaribadega mäng leitakse ekraani keskelt).
- **Kaitsed:** allhoitud hiirenuppu või klahvi kontrollitakse enne sisendit ja tempo ootamise ajal. Ruudu menüü (Teleport/Profession) ajal ei
  klikita; kui see ei sulgu, jäetakse sihtmärk vahele. Kui baasi teleportimise vaade peaks avanema,
  tühistatakse see (Esc, siis paneeli X) ja agent peatub. Stamina akna ilmumisel oste ei tehta ja jaht
  peatub. Muutuv tegevustempo ja puhkepausid on seadistatavad `configs/pacing.json` failis.
- **Stamina:** kui staminat ei jätku, avatakse Regain Stamina aken ja tehakse üks lubatud lisamine:
  kõigepealt tasuta 75 (Claim), siis 10 stamina esemete „×N“ nupp (täidab stamina), siis 50 stamina esemed. 100 stamina diamondiostu (Buy)
  ei valita kunagi. Lisamine kinnitatakse stamina riba muutusest; kinnitamata lisamist ei korrata.
  Piir sessiooni kohta: `--max-refills` (vaikimisi 5). Jahis saavad eesõiguse kaks eri meeskonda,
  kes saadetakse esimesena välja. Nende tagasitee otsing on ülejäänud meeskondade ees prioriteet.
- Marsikella mallid katavad numbreid 0–9. Number 9 lisati mängupildilt, millel oli marsiaeg
  00:01:49. Ebakindla näidu puhul peab agent enne saatmist saama kinnitada, et aeg jääb lubatud piiridesse.
- Logi ja olulised pildid: `runs/rally/<aeg>/`.

Teadaolevad piirangud: marsijoone tuvastus on kalibreeritud meie oma rohelise joone põhjal; teiste
mängijate joonte värvid vajavad kontrolli. Golden Zombie rally kaarti ei tunta veel ära.

## Taustarežiim

Ava BlueStacksis Last War ja maailmakaart ning lülita sisse Android Debug Bridge.
Käivita AutoZombie kaustast PowerShellis. Siin arvutis oli töötava BlueStacksi ADB aadress
`127.0.0.1:5556`. Kui emulaatori ADB aadress erineb, asenda `--serial` väärtus.

```powershell
.\.venv\Scripts\python.exe -X utf8 -u -m autozombie --agent --background --mode both --serial 127.0.0.1:5556 --minutes 120 --max-attacks 10
```

Windowsis saad samal ajal töötada teistes akendes. Jäta Last War emulaatoris avatuks
ning peata sessioon käsuaknas klahvidega **Ctrl+C**, kui soovid samas mängus ise tegutseda.
Taustarežiim eeldab 720 × 1280 mängupilti. Suumikäsk vajab BlueStacksi virtuaalset
kahe sõrme puuteseadet. Ajutise ADB lugemisvea või vale mõõduga kaadri korral proovib agent
võtta samast seadmest värske mängupildi. Jätkamiseks peab pildi mõõt sobima ja Last War
olema aktiivne. Püsiva tõrke korral peatub sessioon veateatega.

## Agendi tegevustempo

Kasutaja soovitud reaktsiooniviivitused, tegevuste tempo ja puhkepausid asuvad
`configs/pacing.json` failis. Need rakenduvad `--agent`
režiimis järgmisel käivitamisel. Juba töötav protsess ei loe seadistust jooksvalt uuesti.

| Muutuja (min / max, sekundites) | Vaikimisi | Mõju |
| --- | --- | --- |
| `reaction_delay_min_seconds` / `reaction_delay_max_seconds` | 0.05 / 0.35 | Juhuslik lisaviivitus tegevuste vahel, enne järgmise värske pildi lugemist |
| `cycle_delay_min_seconds` / `cycle_delay_max_seconds` | 0.03 / 0.08 | Lisaviivitus põhilise otsustustsükli alguses |
| `click_hold_min_seconds` / `click_hold_max_seconds` | 0.04 / 0.08 | Hiirenupu allhoidmise kestus |
| `break_interval_min_seconds` / `break_interval_max_seconds` | 3600 / 5400 | Puhkepaus iga 60–90 minuti järel |
| `break_duration_min_seconds` / `break_duration_max_seconds` | 5 / 15 | Puhkepausi kestus |

`enabled: false` lülitab lisatud tempo muutmise ja puhkepausid välja.
2–3 tunni pikkuse mängimise jooksul tekib selle seadistusega tavaliselt 1–2
lühikest puhkepausi. Sessiooni saab määrata kuni 360 minutiks (`--minutes 360`).
Režiimi `goldies` vaikimisi kestus on 30 minutit.
Iga kestus valitakse määratud vahemikust. Muutuv tempo ei tõenda inimese mängimist.
Vigane vahemik, tundmatu muutuja või mittenumbriline väärtus peatab käivituse.
0–3 sekundit on lisatud viivituse vahemik; ekraanipildi lugemine, tuvastus ja
mängu vaadete avanemise ootamine lisanduvad sellele. Hiirenupu allhoidmine
jääb eraldi lühikeseks vahemikuks 0,06–0,12 s.

Pikk paus toimub ainult peamise töötsükli alguses, mitte poolelioleva liitumise
või stamina lisamise sees. Pärast viivitust loetakse uus ekraanipilt; varem
arvutatud klõpsu ette ei lisata reaktsiooniviivitust. Sessiooni ajapiir kehtib ka
pauside ajal. Ootamist katkestatakse kuni 50 ms sammudega allhoitud klahvi või
hiirenupu tuvastamisel. See kontroll ei ole globaalne sisendisündmuste konks;
väga lühike vahepealne vajutus või ainult hiire liigutamine võib jääda märkamata.

Selle muudatusega lisati päris sisendile akna/protsessi ja tegeliku fookuse
kontroll. Fookuse ebaõnnestumisel sisendit ei saadeta. Eelmise koodi piiratud
muuteklahvide kontroll asendati kõigi allhoitud virtuaalklahvide kontrolliga.

Sessiooni kasutatud seadistus salvestatakse selle logikausta `pacing.json` faili;
puhkepausid logitakse sündmusena `pacing_break`. Oma seadistusfaili saab valida
argumendiga `--pacing-config C:\kaust\pacing.json`.

### Otsimissuuna juhuslik valik

`configs/hunt.json` juhib kaardiotsingut:

| Muutuja | Vaikimisi | Mõju |
| --- | --- | --- |
| `randomize_search_direction` | `true` | Uue otsingu algsuund valitakse neljast põhisuunast |
| `randomize_search_turns` | `true` | MyStyle'i lühikese kohaliku otsingu pöördesuund; üldkaardi sirget otsingut ei muuda |
| `search_max_steps` | `12` | Nihutusi ühes töötsüklis; seejärel jätkatakse samas suunas järgmisest asukohast; 0 kontrollib ainult praegust vaadet |
| `max_march_seconds` | `180` | Lubatud marsi ülempiir sekundites |

Enne liikumist kontrollitakse praegust vaadet. Maailmakaardil valitakse üks põhisuund
ja liigutakse selles edasi kuni vaba sihtmärgi leidmiseni. Tühja töötsükli või
tagasilükatud sihtmärgi järel säilivad suund ja kaardi asukoht. Baasi juurde tagasi
ei minda ega suumita tühjade lõikude vahel sisse. Pärast edukat rünnakut võib
järgmine üldkaardi otsing valida uue suuna. Sessiooni ajapiir ja sisendikaitse
kehtivad ka jätkuva otsingu ajal. Lühike MyStyle'i kohalik otsing säilitab oma suunavaliku.

Sessiooni alguses salvestatakse kasutatud `hunt.json` logikausta. Iga otsingu
suunad salvestatakse `search_plan` sündmusena. Juba töötav agent vajab uute
seadistuste kasutamiseks uuesti käivitamist.

## BlueStacksi mängukaardi suum

Ava **Mängukaardi suum + / −…**. Kasutaja valitud siht on **BlueStacks App Player 3**;
see eelistus on salvestatud `configs/zoom.json` failis. Teist akent automaatselt ei valita.

1. Ava BlueStacksis maailmakaart.
2. Vajuta suumiaknas **Leia aknad** ning kontrolli valitud akent.
3. Vajuta **− Kaugemale** või **+ Lähemale**.
4. Võta põhiaknas uus ekraanipilt ja alusta vajadusel uut simulatsiooni.

Need nupud juhivad päris mängu. Üks vajutus saadab ühe BlueStacksi suumikäsu:
väljasuumimiseks `Ctrl + -`, sissesuumimiseks `Ctrl + =`.
Klahvikäsk eeldab, et BlueStacksi mängu juhtseadistus seda toetab.
Windowsi akna protsessi ja fookust kontrollitakse enne sisendit;
kui fookus ei õnnestu või Ctrl/Shift/Alt/Windowsi klahv on all, käsku ei saadeta.

Suumi muutmisel eemaldatakse vana ekraanipilt ja alustatakse simulatsiooni olekut
uuesti. Ekraanipildi jaoks valitud ADB seade ja suumi sihtaken on eraldi valikud;
veendu, et need viitavad samale emulaatorile. Rakendus ei eelda seda automaatselt.
Zombimallid ei ole veel mitme skaala jaoks kohandatud, seega võib pärast suumi
muutmist vaja minna uusi malle.

`runs/zoom/last-command.json` kinnitab klahvikäsu saatmist, mitte suumi tegelikku
muutumist. Esimene automaatne pärisakna proov peatus fookuse puudumise tõttu;
klahve sel katsel ei saadetud. Vajalik on proov rakenduse suuminupust.

Allikad: [BlueStacksi suumiklahvid](https://www.bluestacks.com/features/game-controls.html),
[juhtseadete täpsemad valikud](https://support.bluestacks.com/hc/en-us/articles/360058638032-Advanced-settings-for-key-controls-in-BlueStacks-5).

Suumiakna saab avada käsurealt:

```powershell
.\.venv\Scripts\python.exe -m autozombie --zoom
```

## Stamina lisamise reeglid

Kasutaja lubatud reeglid on salvestatud `configs/stamina.json` failis ning
otsustusloogika asub `autozombie/stamina.py` moodulis:

- 10- ja 50-stamina esemeid võib kasutada kuni varu lõppemiseni, reserv on 0.
- Esemeid kasutatakse vastavalt vajadusele enne diamondiostu. Luba kogu varu
  kasutamiseks ei tähenda, et piisava stamina korral esemed kohe tühjendatakse.
- Diamondidega on lubatud ühe staminaostu täpne hind **300 või 500**.
  Kõik muud hinnad, sealhulgas väiksemad hinnad, ei ole selle loa osa.
- Tundmatu hind, ebapiisav või tundmatu diamondide saldo ning kinnitamata
  pakkumise liik peatavad ostu.
- Ühe otsusega lisatakse üks ese või tehakse üks ost. Järgmine samm vajab uut
  vaatlust ja eelmise lisamise tulemuse kinnitamist; ootel ostu ei korrata.

Rally õpetamisel saab märgistada ka stamina esemete varu, diamondiostu pakkumise
ja lisamise tulemuse pilte. Need ekraanimärgendid ei loe pakkumise hinda.

Praegu on teostatud otsustusreeglid ja testid. Mängu ekraanilt numbrite lugemine,
ostunupu juhtimine ning ostutulemuse kinnitamine ei ole veel ühendatud.
Rakendus ei tee selles versioonis oste ega kasuta esemeid.

## Arenduse käik

- [Arenduslogi](arendus/logi.md) koondab tehtud töö, otsused ja kontrollide tulemused.
- [Arendusblogis](arendus/blogi/README.md) on pikemad postitused projekti arendusetappidest.

## Kontrollimine

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Testid kontrollivad tuvastuse piiranguid ja ADB adapterit simuleeritud vastustega.
Need ei asenda päris mängupiltidel tehtavat hindamist.

Arhitektuur, etapid ja vastuvõtukriteeriumid: [PLAN.md](PLAN.md).

Pildituvastuse korduvkasutatavad mallid hoitakse protsessi mälus. Pärast mallifailide muutmist käivita agent uuesti.

Agent ei saada suumikäske, ei vaheta üldkaardile ega ava hõivatud zombit meeskondade kontrollimiseks. Samale rünnakukatsele ei saadeta teist Attack- ega March-käsku. Ka kinnitamata March jääb korduskäsu vältimiseks meelde. Tagasiteele pöördunud meeskond ei kustuta juba rünnatud sihtmärgi märget.

Jaht eelistab alati tagasiteele pöördunud meeskonda, ootamata selle baasi jõudmist. Kui tagasitulevat meeskonda pole, kasutatakse ka seni kasutamata baasis olevaid meeskondi, et kõik neli saaksid tööd. Sobiv juba valitud meeskond säilitatakse; kasutamisajalugu lahendab teised viigid. Juba ründavat või tuvastamata olekuga meeskonda ei valita. Vaba meeskonna puudumisel kontrollitakse uuesti lühikese intervalliga, varasemad 8 ja 20 sekundi ooted on eemaldatud. Iga meeskonna jaoks otsitakse eraldi vaba sihtmärk.

Mängustiili reeglid on failis `configs/player_style.json` ja käivitaja on `Start-MyStyle.cmd` (120 min, unlimited attacks and refills). Reeglid põhinevad viieminutilisel pildiseerial `data/observe/20261113T173756/`, mitte väljaõpetatud tegevusmudelil. Nelja meeskonna kasutamine on kasutaja hilisem nõue: salvestuse kõigis 26 valikukaadris oli valitud tagasitulev meeskond, kolmas meeskond seisis baasis. Puhkepausid ja juhuslikud otsingusuunad jäävad varasemate seadistuste järgi.

Salvestuse meeskonnavalikuid saab kontrollida ilma mängule sisendit saatmata:

```powershell
.\.venv\Scripts\python.exe -m autozombie.style_replay data/observe/20261113T173756 --output runs/player-style/replay.json
```

See võrdleb nähtavaid meeskonnavalikuid, mitte kinnitatud rünnakuid ega kogu mängu edukust. Osaliselt avanenud akna või loetamatu nupu korral skript ootab. Stamina lisamine järgib olemasolevat Claim → 10 → 50 esemete järjekorda.

Agent ei saada suumikäske, ei vaheta üldkaardile ega ava hõivatud zombit meeskondade kontrollimiseks. Samale rünnakukatsele ei saadeta teist Attack- ega March-käsku. Ka kinnitamata March jääb korduskäsu vältimiseks meelde. Tagasiteele pöördunud meeskond ei kustuta juba rünnatud sihtmärgi märget.

Kaardi asukohtade võrdlusest jäetakse välja alumised ja külgmised ekraaninupud ning korduvad zombispritid. Detailse, teise kaardiala leidmine ei blokeeri kõiki uusi sihtmärke ühe varasema reservatsiooni tõttu; varasem reservatsioon jääb alles juhuks, kui samasse piirkonda tagasi minnakse. Väheste nähtavate maamärkide või varjatud vaate korral jääb otsus konservatiivseks. Logi eristab marsijoone tõttu ja reservatsiooni tõttu vahele jäetud sihtmärke.

`--max-refills unlimited` removes only the refill count limit. The session deadline and existing permitted refill actions still apply. Diamond purchases are not implemented in the live agent.
