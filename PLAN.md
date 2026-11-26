# AutoZombie arendusplaan

## 1. Eesmärk ja ulatus

Koostatud 13.11.2026.

Kasutaja valitud keskkond: Windowsi Android-emulaator.
Esimene töövoog: kaardilt Golden Zombie leidmine ja ründamine.

Esimene versioon teenindab ühte emulaatorit, ühte kontot ja ühte valitud meeskonda.
Kaamera suurendus, ekraani eraldusvõime ja mängu keel fikseeritakse.
Lisatud ulatus: Golden Zombie ja Zombie Bossi rally’dega liitumise õpetamine
(Zombie Boss lisati kasutaja otsusel 13.11.2026).
Kaardijaht ja rally’ga liitumine on eraldi töövood. Teiste mängijate ründamine
ei kuulu esimese versiooni ulatusse. Stamina täiendamise erand on kirjeldatud allpool;
muud ostud ja muude esemete automaatne kasutamine ei kuulu ulatusse.

Kasutaja lisatud stamina luba: kasutada võib kõiki 10- ja 50-stamina esemeid
(reserv 0); diamondiostu lubatud täpsed hinnad on 300 ja 500 ühe ostu kohta.
Esmalt kasuta esemeid vastavalt järgmise tegevuse vajadusele. Kõrgema või muu
hinna ning lugematu hinna korral ära osta. Iga lisamise järel kinnita tulemus
ning loe varu, hind ja stamina uuesti. Ootel tehingut ei korrata.
Reeglid on `configs/stamina.json` ja `autozombie/stamina.py` failides;
ekraanituvastuse ja mängus tehtavate tegevustega ühendamine on veel ees.

Rally õpetamise esimene teostus kogub käsitsi märgistatud ekraanipilte ning
õpetab kohalikku ekraanietappide klassifikaatorit. Õppe- ja hindamisseansid
hoitakse lahus; identsete piltide korduskasutus on keelatud. Mudel salvestatakse
koos hindamisaruandega. See etapp ei saada mängu liitumiskäske.

Edasine rally töövoog: loend → sihtmärgi kontroll → liitumisvõimaluse kontroll
→ meeskonna valik → saatmine → liitumise kinnituse kontroll.
Enne käskude lisamist tuleb tegelikel piltidel kinnitada Golden Zombie tüüp,
lubatud tase, vaba koht ja aeg, vaba meeskond ning tegelik stamina kasutus.
Muud kui Golden Zombie või Zombie Bossi rally’d, täis või aegunud rally’d ning tundmatud vaated jäetakse vahele.

Tehniline ühendus ja täpne mänguvoog vajavad emulaatoris kinnitamist.
Praegu ei ole kontrollitud, milliseid otsingunuppe mäng Golden Zombie jaoks pakub,
milline on rünnaku hind ega kuidas kuvatakse vaba meeskonda.



## 3. Arhitektuuriotsus: agent, mitte oma LLM-i treenimine

Soovitus on kombineerida pildituvastus, tekstilugemine ja olekumasin.
LLM ei pea otsustama iga puudutust. Esimene prototüüp töötab ilma LLM-ita;
vajaduse tõendamisel lisame olemasoleva nägemisvõimega mudeli.

Andmevoog:

    Emulaator → ekraanipilt → tuvastus → struktureeritud vaatlus
        → olekumasin → tegevusreeglite kontroll → tegevus
        → uus ekraanipilt → tulemuse kontroll → logi

Komponendid:

| Komponent | Vastutus |
| --- | --- |
| Seadmeadapter | ADB ühendus konkreetse seadme ID-ga, pildid, puudutused ja lohistamine |
| Tuvastus | Ekraani olek, nupud, sihtmärgi liik, tase, stamina ja meeskonna olek |
| Otsustusloogika | Järgmise lubatud sammu valik olemasoleva vaatluse põhjal |
| Tegevuste kontroll | Piirangud, värske pilt, õige seade, lubatud ekraan ja tegevus |
| Käivitaja | Üks tegevus korraga; enne uut tegevust eelmise tulemuse kontroll |
| Logimine | Vaatlus, otsuse põhjus, tegevus, tulemus ja vea korral ekraanipilt |

OpenCV mallivõrdlus sobib esialgu stabiilsete nuppude ja ikoonide leidmiseks.
Selle sobivust zombide tuvastamiseks hinnatakse päris piltidel; animatsioon,
taust ja suurenduse muutus võivad nõuda teist meetodit. OCR loeb vajalikke
numbrivälju, mitte kogu ekraani. Objektituvastusmudel lisatakse alles siis,
kui lihtsam lahendus ei saavuta mõõdetud kvaliteeti.

LLM-i võimalik hilisem roll on tundmatu ekraani kirjeldamine ja vea diagnoos.
Mudeli väljund peab vastama skeemile ning läbima samad tegevusreeglid.
Esimeses versioonis põhjustab tundmatu ekraan peatumise. Ekraanil olev tekst
on sisendandmed, mitte agendi juhised; LLM ei saa piiranguid muuta ega
käivitada suvalisi shellikäske. Pilveteenusesse saadetavatelt piltidelt
lõigatakse välja mittevajalik vestlus- ja kontoinfo.

## 4. Esimese versiooni mänguvoog

1. Kontrolli seadme ID-d, eraldusvõimet ja tuntud kaardivaadet.
2. Leia sihtmärk. Eelista mängu enda Golden Zombie otsingut, kui see on olemas;
   muidu kasuta piiratud kaardiala süstemaatilist läbivaatamist.
3. Ava sihtmärgi info ning kontrolli selle tüüpi ja lubatud taset.
4. Kontrolli valitud meeskonna valmisolekut ja värskelt loetud staminat.
5. Kontrolli, et stamina pärast teadaoleva hinnaga rünnakut jääks reservist kõrgemale.
6. Saada üks rünnak ja kontrolli uut ekraani ning marssi kinnitavat olekut.
7. Oota meeskonna vabanemist; ära loe puudutust automaatselt õnnestunud rünnakuks.
8. Märgi tulemus õnnestunuks ainult nähtava kinnituse alusel; muidu märgi teadmata.
9. Korda kuni aja-, rünnakute või stamina piirini.

Olekud: MAP → TARGET_DETAILS → PRECHECK → DISPATCH → VERIFY → WAIT → MAP.
Igal olekul on ooteaja ülempiir ja selge oodatav järgmine vaade.
Tundmatu olek viib PAUSED olekusse; vigane ühendus STOPPED olekusse.
Rünnakukäsku ei korrata pimesi: aegunud vastuse järel kontrollitakse kõigepealt,
kas marss juba väljus. Kaardi läbivaatamisel peetakse külastatud alade arvestust
ning seatakse otsingu aja ja ulatuse piir.

## 5. Tehnoloogiad

- Python: esmase prototüübi, pilditöötluse ja olekumasina jaoks.
- Android SDK Platform-Tools / ADB: emulaatori ekraanipildid ja sisend.
- OpenCV: ekraanipiirkonnad, mallivõrdlus ja tuvastuse visualiseerimine.
- OCR teek: valik pärast mängu fondi ja numbriväljade võrdluskatset.
- Pydantic: vaatluste, seadistuse ja lubatud tegevuste valideerimine.
- pytest: salvestatud piltidel tuvastuse ning olekumasina sisulised testid.
- JSONL: esimese versiooni sündmuslogi; eraldi andmebaasi pole esialgu vaja.

Sõltuvused lukustatakse pärast keskkonna kontrolli. Veebiliides, oma mudeli
treenimine ja mitme agendi süsteem jäävad hilisemaks, kui nende vajadus selgub.

## 6. Arendusetapid ja valmimise tingimused

### A. Keskkond ja käsitsi töövoog

Selgita emulaatori nimi, ADB kättesaadavus, mängu keel ja eraldusvõime.
Kirjelda üks edukas ja üks ebaõnnestunud käsitsi rünnak ning kogu nende pildid.
Alustuseks kogu ligikaudu 30–50 märgistatud pilti, sealhulgas negatiivsed näited:
tavaline zombi, mängija baas, liiga kõrge tase, hõivatud meeskond, ebapiisav
stamina, hüpikaken ja ühenduse katkemine.

Valmis: sisendväljad, ekraanivaated ja nähtavad õnnestumise tunnused on kirjas.

### B. Tuvastus salvestatud piltidel

Ehita analüüsikäsk, mis märgib pildile leitud objektid ning tagastab vaatluse.
Hoia eraldi arendus- ja hindamispildid; sama salvestuse kõrvutised kaadrid
ei tohi sattuda mõlemasse komplekti. Lisa eri taustad ja animatsioonifaasid.

Valmis: eraldi hindamiskomplektis ei pakuta ühtegi valet sihtmärki rünnakuks;
vähemalt 95% teadaolevatest toetatud ekraanidest tuvastatakse õigesti.
Tundmatu või ebaselge pilt annab peatuse, mitte oletuse.
Väike pildikogum kinnitab vaid prototüübi sobivust, mitte üldist töökindlust.

### C. Olekumasin ja simulatsioon

Ehita salvestatud kaadriseeriatega taasesitus ja dry-run režiim, mis logib
tegevuse ilma seadet puudutamata. Kontrolli stamina piire, puuduvat OCR tulemust,
aegunud kaadrit, topeltkäsku, hüpikakent ja kadunud ühendust.

Valmis: teadaolevad vigased olukorrad peatavad töö ning iga otsuse põhjus on logis.

### D. Kontrollitud seadmekatse

Kui konto peal katsetamise tingimused on lahendatud, alusta ühe sammuga korraga
ja seejärel kuni kümne rünnaku pikkuse jälgitava sessiooniga.
Mõõda tuvastusvigu, edukalt kinnitatud rünnakuid, otsustusaega ja staminakulu.

Valmis: igal rünnakul on nähtav kinnitus, ükski lubamatu ost ega tegevus ei käivitu
ning katkestus peatab uute tegevuste saatmise. Stamina ostud võivad toimuda vaid
ülaltoodud erandi piires; suurema hinna, tundmatu hinna ja korduva tehingu
blokeerimist kontrollitakse eraldi. Kümme katset on esmane kontroll,
mitte piisav alus järelevalveta töö usaldamiseks.

### E. Vajaduspõhine täiendamine

Tõrkelogide põhjal otsusta, kas lisada parem OCR, objektituvastus või LLM.
Võrdle täpsust, viivitust ja kulu sama eraldatud hindamiskomplekti peal.
Uue mänguversiooni või ekraanipaigutuse korral korda asjakohaseid kontrolle.

## 7. Töökindluse ja andmete põhimõtted

- Vaikimisi dry-run; seadmega suhtleb korraga üks käivitaja.
- Seadme ID on kohustuslik; mitme leitud emulaatori vahel ei valita juhuslikult.
- Peatamisnupp või klahv ning käsitsi sekkumine peatavad järgmised tegevused.
- Iga tegevuse eel kontrollitakse värsket kaadrit ja oodatud ekraani.
- Geomeetria või suurenduse ootamatu muutus peatab töö.
- Lubatud zombitasemed, meeskond, stamina reserv, sessiooni kestus ja rünnakute
  ülempiir seadistatakse enne käivitust. Puuduv oluline seadistus peatab käivituse.
- Stamina hind loetakse või kinnitatakse; teadmata hinna või OCR vea korral ei rünnata.
- Ostud ja premium-valuuta kulutamine on lubatud ainult stamina erandi piires:
  täpne hind 300 või 500 diamondi ning ainult 10- ja 50-stamina esemed ilma reservita.
  Muid oste ja teisi esemeid ei kasutata. Praegune töölauaprototüüp ei saada veel
  ka lubatud ostude või esemete kasutamise käske.
- Võrgu- ja ootevigu käsitletakse piiratud korduskatsetega; lõputuid tsükleid ei ole.
- Malli skoor ei ole tõenäosus; lävendid valitakse märgistatud piltide põhjal.
- Salasõnu pole botile vaja. Võtmed hoitakse keskkonnamuutujates; neid ei logita.
- Toorpildid ja logid jäävad lokaalseks, neil on mahupiir ja säilitustähtaeg.
- Iga sessioon salvestab seadistuse ning tuvastusversiooni, et viga saaks korrata.

## 8. Kavandatud failistruktuur

    src/autozombie/
        device.py        # ADB adapter
        perception.py    # Pildi analüüs ja OCR
        state_machine.py # Lubatud üleminekud
        policy.py        # Tegevuspiirangud
        runner.py        # Käivitamine, katkestus ja kontroll
        models.py        # Andmeskeemid
    configs/             # Näidisseadistus
    assets/templates/    # Kontrollitud pildimallid
    tests/fixtures/      # Anonüümitud hindamisandmed
    data/                # Lokaalsed pildid, versioonihaldusest väljas
    runs/                # Lokaalsed logid, versioonihaldusest väljas

See on sihtarhitektuur. Esimeses prototüübis on olemas `device.py`,
`perception.py`, `rally.py`, `rally_ui.py`, `stamina.py`, `workflow.py`, `workflow_ui.py`
ja Tkinteri töölaud `app.py`. `workflow.py` tuvastab vaateid ning jälgib dry-run
seansi üleminekuid; `assets/workflow/manifest.json` kirjeldab tuletatud väikseid malle.
Puudutusi saatvat käivitajat ega numbrilugemist ei ole veel loodud.

Lisatud on eraldi käsitsi juhitav BlueStacksi mängukaardi suum (`zoom.py`,
`zoom_ui.py`). Kasutaja valitud siht on BlueStacks App Player 3. Suuminupud
saadavad päris Ctrl + - / Ctrl + = klahvikäsu ainult kontrollitud HD-Player.exe
aknasse, kui see saab fookuse. Rünnaku-, ostu- ja esemekasutuse töövoog jääb
simulatsiooniks. Suumi järel eemaldatakse vana ekraanipilt ja lähtestatakse
simulatsioon. Mitme skaala jaoks kohandatud zombituvastust veel ei ole.

Kaardijahi esmane klikkideta töövoog on olemas: kaart → sihtmärgi info →
meeskonna/stamina kontrolli kavandamine → marsi või tagasipöördumise jälgimine.
Saatmise luba jääb alati keelatuks. Meeskonnaikoonid eristavad olemasolevates
märgistatud näidetes vaba, ründavat ja tagasipöörduvat olekut; see ei asenda
uutel piltidel tehtavat sõltumatut hindamist.

BlueStacksi ADB lubab ainult ekraanipilti; `shell input` vastab „error: closed“ ja
aknasõnumitega saadetud klõpse mäng ei võta. Puudutused vajavad päris hiireklõpsu
(kursor liigub hetkeks BlueStacksi aknasse).

Kasutaja reeglid 13.11.2026:
- Rally’ga liitub ainult baasis olev meeskond või meeskond, mille marss rally juurde on ≤ 10 s
  (`configs/rally.json`). Kontroll on `autozombie/rally_join.py` moodulis: loeb rally nimekirja
  (Zombie Boss, vaba koht, Refresh), meeskondade oleku ja valiku ning marsi aja numbrid.
  Tundmatu number, olek või valik tähendab „ära liitu“. Numbrimallid on olemas 0, 1, 2, 3, 6, 7, 8
  jaoks; ≤ 10 s otsus vajab ainult 0 ja 1. Golden Zombie rally kaardi mall puudub (pilte pole).
- Kaardijahi siht: kõik 4 meeskonda ründavad. Järgmisena saadetakse meeskond, kes just lõpetas
  või on lõpetamisele kõige lähemal; tagasiteel olev meeskond saadetakse otse uuele zombile.
- Kasutaja hilisema soovi järgi lisati seadistatav muutuv tegevustempo ja puhkepausid
  (`configs/pacing.json`, `autozombie/pacing.py`). See asendab varasema juhuslike
  viivituste välistamise. Muutuv tempo ei tõenda inimese mängimist.
  Vaikimisi: reaktsiooni lisaviivitus 0–3 s, tsükli lisaviivitus 0,12–0,32 s,
  kliki allhoidmine 0,06–0,12 s ning 5–15 s paus iga 3600–5400 s järel
  (tavaliselt 1–2 lühikest pausi 2–3 tunni jooksul). Sessiooni ülempiir on 180 minutit;
  vaikimisi kestus ja tegevuste arvupiirid jäävad samaks.
  Pikk paus toimub töötsüklite vahel; reaktsiooniviivitus enne uue pildi lugemist.
  Sessiooni ajapiir ja allhoitud kasutajasisendi kontroll kehtivad ka pauside ajal.
  Kaardiotsingu algsuund ja pöördesuund valitakse juhuslikult; otsing püsib
  piiratud spiraalil ja ühe otsingu ruudustikukohti ei korrata. Lülitid ning
  0–12 nihutuse ülempiir asuvad `configs/hunt.json` failis. Iga suunaplaan logitakse.

Esimene juhitud katse 13.11.2026: 3 Golden Zombie rünnakut ja 1 Zombie Bossi rally’ga liitumine,
kõik kinnitatud ekraanil. Täiendavad leiud:
- Ctrl + hiirerull suumib kaarti; rull ilma Ctrl-ita nihutab kaarti.
- Golden Zombie otsingut mängus pole; väljasuumitud kaardil on see oranžikaskollane okastega kolju.
  Kuju + värvi kontroll leidis kõik kontrollpildi kuldsed koljud, valepositiivideta.
- Mallidel on viga: „March Queues“ pealkiri tähendas mallidele marssi ka 0/4 korral.
- Rally nimekiri ei uuene ise; uue rally korral ilmub nupp Refresh.
- Ekraanimudel: täiesti uues läbimängus 48/50; vead ainult tundmatutel vaadetel (menüüd).

Kasutaja mängu jälgimine 13.11.2026 (5 min, `data/observe/20261113T173756/`): marsid 3–37 s,
peaaegu alati tagasitulev meeskond, ründab tapetu kõrval sisse suumitud kaardil; stamina lisas
Claim 75 + 10 stamina esemetega (10 × 12), diamondidega ei ostnud. Kasutaja kinnitas: stamina lisamine
tasuta/esemetega on agendil lubatud; jahis kasutatakse kõiki 4 meeskonda.

## 9. Järgmine konkreetne samm

Tuvasta kasutatav emulaator ja kogu ühe käsitsi Golden Zombie rünnaku ekraanivoog.
Seejärel ehita esimene salvestatud pilti analüüsiv prototüüp, mis näitab tuvastatud
sihtmärki ja põhjendab, kas seda tohiks seadistatud piirides rünnata.

## Tehnilised allikad

- ADB ametlik dokumentatsioon: https://developer.android.com/tools/adb
- OpenCV mallivõrdluse dokumentatsioon: https://docs.opencv.org/4.x/d4/dc6/tutorial_py_template_matching.html

ADB dokumentatsioon kinnitab seadmega suhtlemise ja ekraanipiltide võimalust.
OpenCV dokumentatsioon kirjeldab mallivõrdluse meetodit. Selle plaani arhitektuur,
etapid ja vastuvõtukriteeriumid on projektipõhised soovitused.
