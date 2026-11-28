# Stripe API pro předplatné Matika mimo stresu

API vytváří měsíční Stripe Checkout, ověřuje stav předplatného přímo u Stripe a vytváří zákaznický portál pro změnu nebo zrušení předplatného. Tajný Stripe klíč zůstává pouze v proměnných prostředí backendu.

## Nasazení

1. V Renderu vytvoř Blueprint z tohoto GitHub repozitáře a potvrď službu `matika-mimo-stresu-api` definovanou v `render.yaml`.
2. V Stripe Dashboardu založ dva produkty s opakovanou měsíční cenou: 500 Kč a 1 000 Kč. Pro testování použij testovací režim. V nastavení portálu zákazníků povol zobrazení předplatného a jeho zrušení.
3. Do proměnných prostředí Render služby vlož `STRIPE_SECRET_KEY`, ID příslušných opakovaných cen (`STRIPE_PRICE_PLUS`, `STRIPE_PRICE_COMPLETE`) a případně ID konfigurace portálu. Tajné klíče nikdy nevkládej do HTML ani do veřejného repozitáře.
4. Po nasazení ověř `/health`. Pokud Render přidělí jiné URL než `https://matika-mimo-stresu-api.onrender.com`, uprav `API_BASE_URL` v `predplatne.html` na skutečnou URL API.
5. V Stripe nastav veřejnou HTTPS adresu webhooku pouze pokud budeš později rozšiřovat aplikaci o synchronizaci oprávnění. Aktuální API se stav předplatného dotazuje živě přes Stripe.

## Tok pro zákazníka

- Kliknutí na placený tarif otevře Stripe Checkout.
- Po úspěšné platbě se ID Checkout Session uloží v prohlížeči zákazníka a zobrazí se aktuální stav.
- Tlačítko v sekci „Správa předplatného“ otevře Stripe Customer Portal, kde může zákazník vypnout obnovování. Uživatelský přístup řídí Stripe do konce zaplaceného období.
- Stránka je statická a veřejně dostupná; toto napojení zajišťuje skutečné účtování a správu předplatného, ale samo o sobě nezabezpečuje neveřejný obsah ani serverové účtování každé procvičovací funkce.
