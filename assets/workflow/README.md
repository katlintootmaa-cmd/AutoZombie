# Töövoo tuvastusmallid

Need mallid on lõigatud kasutaja olemasolevatest mallidest ja ekraanipiltidest.
Originaalid asuvad `assets/templates/` kaustas ning neid ei muudeta.
Kõik lõiked, allikad, otsingupiirkonnad ja lävendid on `manifest.json` failis.

Töövoog toetab praegu ainult 720 × 1280 pilti ja praegust paigutust/suumi.
Otsingupiirkonnad on piiratud, et näiteks meeskonnaikooni ei otsitaks teistelt
ekraanielementidelt. Meeskondade neli asukohta on `workflow.py` failis.

Vaba oleku ikooni lävend 0,88 valiti olemasolevate käsitsi üle vaadatud näidete
põhjal: eri meeskondade ikoonide halltoonivasted olid umbes 0,89–1,00.
See on esialgne seadistus. Näited kattuvad arendusandmetega ning ei tõenda
töökindlust uutel kaadritel või pärast mängu uuendamist.

`goldie` ja `goldie_1` on olemasolevate kandidaatide koopiad. Nende leidmine ei
kinnita sihtmärgi liiki ega taset. Kingiikooni ega meeskonnaportreed ei kasutata
lahinguvõidu või meeskonna valmisoleku tõendina.

Kogu töövoog on dry-run: tuvastus ei anna käivitajale ostu- ega rünnakuluba.

Välja suumitud kaardi jaoks lisandus `overview_goldie`, mis pärineb kasutaja
`map_goldie` mallist. Tasemenumber on lõikest välja jäetud. Lisaks kujule
kontrollitakse kolju oranži värvi, et punaseid koljusid mitte samastada.
Vaate eristamiseks kasutatakse ekraani allosas asuvat kodunupu markerit.
Uuel lähtepildil tuvastati neli täielikult nähtavat kandidaati; ääres lõigatud
või kasutajaliidese taga olevaid ikoone ei kinnitata. Tase vajab endiselt eraldi lugemist.
