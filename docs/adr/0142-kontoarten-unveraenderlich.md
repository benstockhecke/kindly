# ADR-0142: Kontoarten sind unveränderlich

- Status: Angenommen
- Datum: 2026-12-09
- Ergänzt ADR-0012, ADR-0014, ADR-0033 und ADR-0057, ändert in ADR-0012 die Aktionen je Konto

## Kontext

Ben (2026-12-09): „Ich will, dass die Accounttypen Fach-, Verwaltungs- und Nutzeraccount niemals in eine der anderen beiden Formen umgestellt werden können. Das sind grundlegend verschiedene Arten. Innerhalb dieser Arten kann es verschiedene Rollen geben, abgesehen bei Nutzern, diese sind immer ausschließlich Nutzer.“

Bisher war die Kontoart auf zwei Felder verteilt: `account_type` (Person oder Fachkonto) und `is_staff` (Verwaltungskonto) obendrauf. Umstellen ließ sich auf mehreren Wegen:

- die Aktion „Verwaltungskonto ja/nein“ in der Verwaltung (`make_admin`, `make_user`);
- `manage.py invite_user --grant` und `--resend --staff`, die ein bestehendes Konto zum Verwaltungskonto machten;
- jeder Code, der `account_type` oder `is_staff` nach dem Anlegen setzt (Einladung, Registrierung als Fachkonto).

Ein Fachkonto mit `is_staff` war technisch möglich. Ein umgestelltes Personenkonto behielt seine Gesundheitsdaten unter seinem Pseudonym (VER-01, ADR-0141).

## Entscheidung

1. **Drei Kontoarten in einem Feld:** `account_type` ist `person`, `professional` oder `admin`. `is_staff` bleibt als Spalte, weil Django es liest, ist aber genau „Kontoart admin“. Zwei Prüfregeln in der Datenbank sichern das (`user_staff_is_admin_kind`, `user_superuser_is_admin_kind`): `is_staff` gleich Kontoart `admin`, „alle Rechte“ nur für Verwaltungskonten.
2. **Die Kontoart wird beim Anlegen gewählt und ändert sich nie.** Ein Trigger in der Datenbank (`accounts_user_kind_fixed`) lehnt jede Änderung von `account_type` und `is_staff` ab. Das gilt für jeden Weg: Verwaltung, Djangos Admin, Server-Befehle, eigenen Code, SQL-Konsole der Anwendung. Im Formular ist das Feld nicht änderbar (`editable=False`).
3. **Rollen nur innerhalb einer Art:**
   - **Verwaltungskonten:** Rollen der Verwaltung (ADR-0014) und „alle Rechte“. Ein Trigger lehnt Rollen und Einzelrechte für andere Konten ab (`accounts_roles_for_admins`).
   - **Fachkonten:** Praxis-Verwaltung und Mitglied einer Praxis (ADR-0057). Ein Trigger lehnt Praxis-Mitgliedschaften anderer Konten ab (`accounts_practice_for_professionals`).
   - **Personenkonten:** keine Rollen.
4. **Wege, die es nicht mehr gibt:**
   - die Aktion „Verwaltungskonto ja/nein“; die Kontoseite zeigt sie nicht mehr, der Aufruf gibt 403;
   - `invite_user --grant` gibt nur noch einem bestehenden **Verwaltungskonto** alle Rechte (Notfall-Rückfallebene aus ADR-0075 bleibt); `--resend --staff` lehnt ein Konto anderer Art ab;
   - die Registrierung als Fachkonto legt das Konto gleich als Fachkonto an (`AccountAdapter.save_user`), statt erst als Person.
5. **Wer beides braucht, hat zwei Konten mit zwei Adressen**, wie schon in ADR-0012.
6. **Umstellung bestehender Daten** (Migration `accounts.0028`): Konten mit `is_staff` oder `is_superuser` werden zur Kontoart `admin`. Gibt es ein Fachkonto, das zugleich Verwaltungskonto ist, oder Rollen bzw. Praxis-Mitgliedschaften bei Konten der falschen Art, bricht die Migration ab und nennt nur die Anzahl. Sie löscht nichts. Die Probe gegen die Sicherung der Produktion (`rehearse.sh`) zeigt das vor dem Update.

## Alternativen

- **Nur die Aktion entfernen, ohne Sperre in der Datenbank:** weniger Aufwand, aber jeder künftige Code oder Djangos Admin könnte die Art wieder ändern. Bens „niemals“ verlangt die Sperre an der Stelle, die jeder Weg passiert.
- **`is_staff` ganz entfernen:** sauberer, aber Djangos Admin und viele Abfragen lesen es. Die Prüfregel macht es gleichwertig, ohne den Umbau.

## Folgen

- Ein Verwaltungskonto wird nie zum Personenkonto. Daten, die ein Konto als Person angelegt hat, kommen nie unter ein Verwaltungskonto.
- Ein Konto der falschen Art lässt sich nur löschen und neu anlegen, mit einer anderen Adresse oder nach der Löschung.
- Die Tests legen Fachkonten gleich als Fachkonten an (`make_user(kind="professional")`). Regressionstests: `tests/test_account_kinds.py`.
