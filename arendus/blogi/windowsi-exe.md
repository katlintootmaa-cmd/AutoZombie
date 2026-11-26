# AutoZombie ühe Windowsi EXE-na

Tegin AutoZombie jaoks `Build-AutoZombie.ps1` skripti, mis pakib Pythoni, Tkinteri, pilditöötluse teegid, mallid ja vaikeseaded ühte faili `dist/AutoZombie.exe`. Topeltklõps avab töölaua. PowerShellist käivitades saab kasutada ka seniseid käsurea lippe.

PyInstaller pakib failid käivitamisel ajutisse kausta. Püsiva asukoha jaoks võtsin kasutusele `%LOCALAPPDATA%\AutoZombie`. Mallid ja seadistusfailid kopeeritakse sinna esimesel käivitamisel. Pärast seda jäävad kasutaja muudetud seaded alles ning uued ekraanipildid, mudelid ja logid lähevad samasse kasutajakausta. Pakett sisaldab projekti vaikefaile ning kasutaja varasemad andmed asuvad lähtekoodiga versiooni kaustas. [PyInstalleri dokumentatsioon](https://www.pyinstaller.org/en/stable/runtime-information.html)

BlueStacksi puhul kasutab EXE sama ADB otsingut nagu lähtekoodist käivitatav rakendus. Levinud paigalduskohtades leiab see `HD-Adb.exe` automaatselt ja seade valitakse töölaua loendist.

Esimeses ehituskeskkonnas ei suutnud Tcl leida kasutatavat `init.tcl` faili ja PyInstaller jättis Tkinteri paketist välja. Lisasin ehitusskripti Tcl-i käivitusproovi, et selline viga katkestaks ehituse enne pakkimist. Windowsi tavakasutaja keskkonnas leidis PyInstaller Tcl/Tk teegid ning lisas need paketti.

Proovikäivitusel avas eraldi kausta kopeeritud EXE töölaua ja simulatsiooni, tundis salvestatud pildil ära sihtmärgi ning kirjutas vaatluse kasutajakausta. Teisel käivitusel säilis proovi käigus muudetud seadistus. ADB kontrollis leidis EXE BlueStacksi tööriista ja teatas õigesti, et valitud proovitunnusega seade polnud ühendatud.
