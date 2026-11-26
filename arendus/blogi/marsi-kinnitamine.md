# Kuidas agent kinnitab uue marsi

Meeskonnavaliku aken võib sulguda enne, kui mängus on näha, mis March-käsust sai. Nüüd jälgib agent marsijärjekorrast valitud meeskonna portreed ja tema sihtkoha rida. Rünnak läheb arvesse siis, kui seal ilmub sama meeskonna uus väljuv marss. Varem nähtud sihtkoha kella tiksumine üksi kinnituseks ei piisa. Käsk jääb ka kinnituse puudumisel arvestusse, et sama sihtmärki kohe uuesti rünnata ei proovita. [Marsijärjekorra tuvastus](../../autozombie/hunter.py)

Sellest kinnitusest sõltub ka jahi mõõdik. Logi salvestab aja esimesest nähtud Returning-olekust sama meeskonna järgmise kinnitatud marsini. Sessiooni kokkuvõttes näeb mõõdetud aegade mediaani ja pooleli jäänud ootamisi. Mõõtmist on kontrollitud salvestatud kaadrite ja automaattestidega. Päris kuldsete zombide jahi võrdlusaeg on veel kogumata. [Mõõtmise juhend](../../MY_STYLE.md#jahi-mõõtmine)

Marsiaega loeb agent enne käsu saatmist. Varem jäi 9 loetamatuks, kuni leidsin ühe mängukaadri ajaga 00:01:49. Sellest võetud mall luges kontrollis viimase numbri välja. Ülejäänud 106 salvestatud kella lugemid jäid samaks. [Kontrollide tulemused](../logi.md#2026-11-26)
