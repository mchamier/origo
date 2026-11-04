AI Spec Framework – opis celu (wersja robocza 0.1)
1. Wizja

Narzędzie, które pozwala nietechnicznej osobie opisać aplikację w rozmowie z AI. Rozmowa zamienia się w ustrukturyzowany, wielopoziomowy spec z pełną traceability, a ten spec zasila implementację przez istniejące agenty kodujące. Jedno źródło prawdy łączy intencję autora, wymagania, kod i testy.

Wartość nie leży w generowaniu kodu (to robią inni), tylko w dwóch rzeczach. Pierwsza to wygodne wydobycie wymagań od nie-inżyniera. Druga to utrzymanie spójności między tym, co miało powstać, a tym, co powstało.

2. Problem
Nietechniczni autorzy nie potrafią napisać kompletnej specyfikacji. Pomijają przypadki błędów, role i kryteria akceptacji.
Narzędzia PM (ChatPRD i podobne) dają prozę, której maszyna nie zweryfikuje.
Narzędzia SDD (Spec Kit, Kiro, OpenSpec) są dla developerów i pracują na płaskim Markdownie bez typów i linków.
Ciężkie narzędzia RE (Polarion, codebeamer) mają traceability, ale nie mają UX dla nie-inżyniera ani ścieżki do agentów.
Po implementacji spec i kod się rozjeżdżają, a nikt tego nie wykrywa.
3. Użytkownicy
Autor nietechniczny opisuje, czego chce, zatwierdza propozycje i nigdy nie dotyka YAML-a.
Inżynier / integrator przegląda spec, rozpisuje niższe warstwy, uruchamia implementację i pilnuje jakości.
Agent kodujący (Claude Code, Spec Kit itp.) konsumuje zadania per feature i raportuje wynik z linkami do wymagań.
4. Cele
G1. Wywiad: agent prowadzi nietechnicznego autora przez opis aplikacji, sterowany lukami w modelu, a nie swobodnym czatem.
G2. Model speca: typowane, linkowane obiekty w YAML w Gicie, walidowane schematem.
G3. Walidacja deterministyczna: reguły kompletności i spójności sprawdzają każdą zmianę, również tę zaproponowaną przez LLM.
G4. Kompilacja do needs.json: spec jest widoczny w Sphinx-Needs (needimport) bez wymyślania własnego formatu wymiany.
G5. Implementacja per feature: most MCP przekazuje agentowi kodującemu zadanie z kontekstem i odbiera wynik z linkami do wymagań.
G6. Traceability i dryf: zmiana wymagania nadrzędnego oznacza dzieci jako suspect, a kod i testy są podlinkowane do wymagań.
5. Poza zakresem (non-goals)
Własny silnik generowania kodu.
Nowy standard formatu wymagań. Używamy YAML jako formatu autorskiego i needs.json jako docelowego.
Własne UI w MVP. Interfejsem jest rozmowa z Claude plus build Sphinx-Needs.
Pełne ISO 26262. Profil safety jest możliwy później jako wtyczka.
Eksport do ReqIF i integracje z narzędziami enterprise w MVP.
6. Zasady projektowe
LLM proponuje, a deterministyczny walidator i człowiek decydują.
Stan żyje w plikach YAML, nie w historii czatu, więc sesje można przerywać i wznawiać.
Górna warstwa zostaje płytka, a niższe warstwy rozpisuje się per feature, na żądanie.
Każdy obiekt ma pochodzenie: source (cytat autora) albo proposed_by_ai.
Odpowiedź „nie wiem” nie blokuje pracy, tylko staje się open_question.
Schemat jest rozszerzalny przez profile (rdzeń plus opcjonalny safety).
Nie wymyślamy na nowo tego, co istnieje: Sphinx-Needs, MCP i istniejące agenty kodujące.
7. Model danych (rdzeń)

Typy obiektów:

vision – cel aplikacji (jeden na projekt)
role – typ użytkownika
feature – funkcja z perspektywy autora
story – scenariusz użycia w ramach funkcji
screen – ekran lub widok
req – wymaganie (warstwa inżynierska)
test – test lub kryterium weryfikacji
open_question – nierozstrzygnięta kwestia

Wspólne atrybuty: id, type, title, status (draft / proposed_by_ai / approved / suspect), source, criticality (low / medium / high), acceptance (Given/When/Then), failure_cases.

Linki: parent (hierarchia między warstwami), uses_screen, actor (do role), verifies (od test do req/story), implemented_by (ścieżka do kodu lub commit).

Przykład:

yaml
- id: FEAT_003
  type: feature
  title: Rezerwacja wizyty
  actor: ROLE_CLIENT
  status: approved
  criticality: medium
  source: "chcę żeby klient mógł sam się zapisać"
  acceptance:
    - given: wolny termin
      when: klient wybiera termin i potwierdza
      then: wizyta jest zapisana i klient dostaje potwierdzenie
  failure_cases:
    - termin zajęty w międzyczasie
8. Komponenty
Spec store: pliki YAML w repozytorium (granulacja do decyzji, patrz pkt 12).
Schemat: definicja typów, atrybutów i linków, z której powstaje walidacja struktury.
Walidator: reguły kompletności (luki) i spójności (linki, statusy, suspect). Zwraca listę luk z priorytetami.
Kompilator: YAML do needs.json, plus konfiguracja projektu Sphinx-Needs z typami.
Agent-wywiadowca: prompt z fazami wywiadu i pętlą luka → pytanie → aktualizacja modelu.
Serwer MCP z narzędziami get_spec_state, list_gaps, upsert_object, add_open_question, render_preview, compile_and_validate, implement_feature.
Podgląd: czytelne podsumowanie stanu dla autora (lista funkcji, scenariusze, postęp).
Most implementacyjny: paczka kontekstu dla agenta kodującego per feature i zapis linków zwrotnych.
9. Główne przepływy
Wywiad: autor rozmawia, agent wypełnia model przez upsert_object, walidator zgłasza luki, agent dopytuje, a autor na końcu zatwierdza.
Rozpisanie w dół: inżynier wybiera feature, AI proponuje req i test, inżynier zatwierdza.
Implementacja: implement_feature przekazuje kontekst agentowi, wynik wraca z linkami implemented_by, a testy dostają verifies.
Zmiana: edycja obiektu nadrzędnego oznacza dzieci jako suspect, a te wracają do przeglądu.
10. MVP i kryteria akceptacji

MVP obejmuje G1–G4 w pełni, a G5–G6 w wersji podstawowej.

Kryteria:

Nietechniczna osoba opisuje małą aplikację (5–10 funkcji) w jednej lub dwóch sesjach i ani razu nie widzi YAML-a.
Wynikowy spec przechodzi walidację bez luk blokujących, a otwarte kwestie są jawnie wylistowane.
Build Sphinx-Needs pokazuje wszystkie obiekty z linkami.
Co najmniej jeden feature zostaje zaimplementowany przez agenta, a kod i test są podlinkowane do wymagań.
Zmiana jednego feature poprawnie oznacza dzieci jako suspect.
11. Ewaluacja

Symulowani klienci: LLM gra nietechnicznego autora z ukrytym, kompletnym specem. Metryki:

recall – odsetek ukrytych wymagań wydobytych przez wywiadowcę,
precyzja – odsetek zmyślonych wymagań,
liczba pytań do osiągnięcia progu pokrycia.

Do tego 2–3 testy z prawdziwymi nietechnicznymi osobami.

12. Otwarte decyzje
Granulacja plików: jeden plik na obiekt (jak Doorstop) czy jeden plik na feature?
Format schematu: własny schemat w Pythonie czy TRLC?
Język speca: polski, angielski czy dowolny?
Integracja ze Sphinx-Needs: needimport z needs.json czy external needs?
Implementacja: Claude Code bezpośrednio czy przez Spec Kit?
Stack: moja propozycja to Python z uv, Pydantic do schematu, MCP Python SDK i Sphinx-Needs.
Kwestie formalne: umowy i IP, do wyjaśnienia przed publicznym startem.
13. Następne kroki
Rozstrzygnąć otwarte decyzje z punktu 12.
Zdefiniować schemat rdzenia i reguły walidatora.
Zbudować serwer MCP z narzędziami speca (bez implementacji).
Napisać prompt wywiadowcy i przetestować go na symulowanym kliencie.
Dodać kompilację do needs.json i most implementacyjny.

Jeśli chcesz, w następnym kroku mogę zacząć od rozstrzygnięcia decyzji z punktu 12. Proponuję każdą omówić krótko z rekomendacją, a dopiero potem przejść do schematu.