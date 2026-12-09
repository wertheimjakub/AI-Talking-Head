import sys; sys.path.insert(0,r'CESTA_K/_system')
from styl import *
# Ukazka (vymysleny prepis): „Tři chyby, které děláš u snídaně. ... Jsem Jana, výživová poradkyně ... Napiš do komentářů SNÍDANĚ.“
strih(bez_pauz('0111',3.2,10.0)+[(c,a,b,'svih') if i==0 else (c,a,b) for i,(c,a,b) in enumerate(bez_pauz('0121',2.16,8.2))])  # pauzy a nadechy vzdy pryc
D=strihy()[0]
# hook: 1-2 slova za hlavou uz na prvnim snimku (Luxe Shine), slib nebo problem
titulky([('Tři chyby,',-.2),('které děláš',t('které'))],t('snídaně'))
hook('u snídaně',2.55,150,t('snídaně'))
spolu('a první je',t('první'),'sladké',t('sladké'),4.2,240)  # odpocet cisel jen na vyzadani
karty(t('cukr')-.02,('graf',t('cukr')),('fotky/produkt.png',t('bílkoviny')))  # obrazek z fotky/ ma prednost pred ikonou
hrud('cukr',t('cukr'),t('bílkoviny')-.04,214,sablona='follower')
hrud('bílkoviny',t('bílkoviny'),D,256,sablona='flicker',in_s=.5,ven='strih',zare=1,zvuk='duraz')
# predstaveni (orbit jen na vyzadani: orbit(7.3,10.3))
titulky([('Jsem',D+.06),('výživová',t('výživová')),('poradkyně',t('poradkyně'))],t('Jana',po=D))
spolu('jmenuji se',t('jmenuji'),'Jana Nováková',t('Jana'),8.9,150,mv=78,barva='bila',sablona='write')
nad('30 %',9.32,10.18,350,vys=.04,proklad=0,ven='flicker',zare=1,zvuk='dopad')
spolu('napiš do komentářů',t('napiš'),'SNÍDANĚ',t('SNÍDANĚ'),konec(),290,barva='sklo',sablona='flicker',in_s=.6,ven='strih',zvuk='duraz')  # CTA
uloz(svihy=[10.96])
