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
