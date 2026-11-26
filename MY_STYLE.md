# MyStyle: sama kaart, üks rünnak sihtmärgi kohta

Käivita `Start-MyStyle.cmd`: 120 minutit, piiramatud rünnakud ja stamina lisamised.

1. Ava mängu tavaline maailmakaart enda valitud suumiga.
2. Agent kontrollib praegusel kaardivaatel nähtavaid vabu Golden Zombie’sid. Kui üks kandidaat ei sobi, võtab ta värske pildi ja kontrollib järgmist enne kaardi liigutamist.
3. Põhipaariks saab kaks eri meeskonda, kelle agent selles sessioonis esimesena rünnakule saadab. Need võivad olla näiteks meeskonnad 3 ja 4. Pärast esimese saatmist jätkab agent sama kaardiala läbivaatamist, et leida järgmisele meeskonnale sihtmärk. Kui mõlemad on väljas, jälgib ta marsijärjekorda.
4. Kui nende marsireale ilmub „Returning“, vajutab agent selle meeskonna pildile ja otsib talle sealt järgmist vaba Golden Zombie’t. Agent kontrollib keskvaadet ja seejärel kuni kaheksat kattuvat kõrvalvaadet meeskonna ümber. `hunt_local_view` näitab logis iga kontrollitud vaate nihet.
5. Ülejäänud kaks meeskonda tulevad kõne alla pärast põhipaari mõlema meeskonna tagasitee otsingut. Lisameeskond saab rünnata praegusel kaardivaatel nähtavat zombit ajal, mil põhipaar on väljas.

Enne kaardil klikkimist kontrollib agent tasemesilti ning Golden Zombie nägu ja kiivrit. Kullakaevandused jäetakse vahele.

Agent ei suumi välja, ei vaheta üldkaardile ega ava hõivatud zombit meeskondade kontrollimiseks. Rünnak läheb arvesse, kui marsijärjekorras kinnitatakse sama meeskonna uus väljuv marss. Samale rünnakukatsele ei saadeta teist Attack- ega March-käsku. Ka kinnitamata March jääb korduskäsu vältimiseks meelde. Tagasiteele pöördunud meeskond ei kustuta juba rünnatud sihtmärgi märget.

Marsi ülempiir on `configs/hunt.json` järgi 240 sekundit (4 min). Kui loetud marsiaeg on pikem, jätab agent zombi vahele ja kontrollib samal vaatel teisi kandidaate. Kui terve vaade on kontrollitud ja põhimeeskondade tagasitulekut parajasti ei oodata, pöörab agent otsingusuunda päripäeva. Enne sessiooni esimest March-käsku võib ta alustada uut suunda baasi juurest. Pärast seda otsib ta edasi praeguse kaardiala ümbruses. Tundmatut sihtmärki, hõivatud zombit ega veel ründavat meeskonda ei kasutata.

Tasuta Claim ning 10/50 stamina esemed on lubatud. Diamondiostude reegel lubab ainult täpselt 300 või 500, kuid päris mänguagent neid oste veel ei tee. Piiramatud lisamised eemaldavad ainult lisamiste arvupiiri.

Allhoitud hiirenupp või klahv peatab agendi. Kui mäng on üldkaardil, suumib agent (kasutaja loal) ükshaaval sisse, kuni tavakaart paistab; kui 12 sammust ei piisa, agent peatub.

## Jahi mõõtmine

Kuldsete zombide jahi eraldi mõõtmiseks kasuta režiimi `--mode goldies`. Sessiooni kaustas `runs/rally/<aeg>/` on kaks andmeallikat.

- `hunt-diagnostics/events.jsonl` seob vahelejätmise põhjuse kaardilõiguga. Näiteks saad kontrollida, kas marsijoon suundus tuvastatud zombini või kas värske pilt jättis sihtmärgi kinnitamata. Marsiaja tõttu vahele jäetud sihtmärgi pildile lisatakse ka kell. Lõigud on samas kaustas ja neid salvestatakse sessiooni kohta kuni 120.
- `log.jsonl` sisaldab sündmust `hunt_return_to_march` iga mõõdetud vaheaja kohta alates esimesest nähtud „Returning“ olekust kuni sama meeskonna järgmise kinnitatud Golden Zombie marsini. Sessiooni lõpus võtab `hunt_return_summary` kokku mõõdetud ajad ja pooleli jäänud ootamised.
