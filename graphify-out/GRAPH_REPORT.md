# Graph Report - Maria-Cacau-App  (2026-12-22)

## Corpus Check
- 493 files · ~158,768 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 14 file(s) not represented in the graph (top: (none) 7, .toml 2, .css 2)

## Summary
- 7716 nodes · 18892 edges · 364 communities (199 shown, 165 thin omitted)
- Extraction: 87% EXTRACTED · 13% INFERRED · 0% AMBIGUOUS · INFERRED: 2491 edges (avg confidence: 0.88)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `1696b282`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- data_source/errors/_errors.py
- Maria-Cacau-Contagem/maria_cacau/features/home/sub_features/delivery/domain/models.py
- DriverError
- SecurityStorage
- Maria-Cacau-Contagem/maria_cacau/core/network/api.py
- BackgroundTasks
- content.py
- .log
- _Harness
- shared/models.py
- DataSourceProtocol
- _SheetsSection
- parse_version
- Enum
- json
- DSChart
- LogSpy
- from_response
- SecurityStorage
- AppSession
- Maria-Cacau-Contagem/maria_cacau/backend/utils/numbers.py
- RecordingClient
- SummaryView
- DriverWindow
- StorageIndex
- screens/updates.py
- support/updates.py
- SettingsView
- BackendSpy
- Driver
- TestObservabilityFormat
- test_file.py
- world.py
- re
- MetaConversionUseCase
- strings.py
- with
- summary/domain/use_case.py
- SettingsUseCase
- Traffic
- maria_cacau/core/network/__init__.py
- bump
- MetaScreen
- call
- test_actions.py
- unexpected_error
- steps/common.py
- KeychainStorage
- Maria-Cacau-Contagem/maria_cacau/backend/data_source/sheet_mapper.py
- deliveries/service.py
- StatusBarController
- pre-merge.yml
- FakeServer
- http_response
- ProductsScreen
- Patches
- Recorder
- test_missing_help.py
- test_traffic.py
- success
- HTTPResponse
- _security.py
- conversion_order
- attributes
- .test_success_saves_the_moment
- .get_by_date
- QueryGate
- build_environment
- test_driver_evidence.py
- .set
- driver/cli.py
- with
- install
- source/controller.py
- TestSheetsUseCaseBackendFailure
- Path
- PendingInstall
- SettingsScreen
- StatusBarController
- steps/settings.py
- code-standardize.yml
- DeliveryView
- MonkeyPatch
- test_setup.py
- spy_log
- NetworkCommands
- .get_by_period
- connect
- CacheStorage
- steps/meta.py
- engine/cli.py
- GoogleSheetsDataSource
- CpfValidationView
- updates
- is_signed
- RegistrationTests
- result
- SummaryViewModel
- check
- .test_number_label
- with
- describe.py
- steps/products.py
- Command
- policies
- Dictionary
- .test_compares_by_number
- pull_request_template.md
- OrderModel
- DeliveriesScreen
- main
- Maria Cacau — App
- _Observability
- meta_conversion/domain/events.py
- AppInitUseCase
- start
- meta_conversion/domain/signals.py
- Clock
- OrdersRepository
- HomeFeaturesModel
- screen_of
- clean_config
- ParsingTests
- server
- MockDataSource
- MetaConversionView
- reports.py
- test_real_meta.py
- maria-cacau
- test_real_network.py
- unit/test_isolation.py
- test_network.py
- tests/conftest.py
- _installer_payload
- addon.py
- SaveDialog
- Path
- ReportScreen
- mask_value
- job
- FileStorage
- steps/deliveries.py
- App
- evidence.py
- refuse_output
- phrases.py
- Simulation
- pipeline
- Overlay
- .reopen_app
- ProductsSummaryModel
- engine/overlay.py
- UpdatesViewModel
- meta_conversion/domain/use_case.py
- UpdatesController
- _read_app_info
- app-tests/steps/__init__.py
- TestSecurityStorageIndexedKeychainUnavailable
- load_errors
- test_handlers.py
- Calls
- ProductRowModel
- recheck
- frozen_datetime
- test_real_sheets.py
- Path
- delivery/presentation/test_controller.py
- system.py
- settings/presentation/test_controller.py
- driver
- SheetsRepository
- ValidateTests
- ReleaseSource
- ._section
- policies
- UpdatesScreen
- _SheetFormCard
- judge
- opening.py
- test_helpers.py
- UpdatesFooterView
- UpdatesSectionView
- _HelpSection
- _SecuritySection
- AppCoordinator
- MetaConversionController
- AuthController
- App
- notion.py
- PageReader
- ErrorModel
- RunWithFakeAppTests
- reading.py
- test_main.py
- site.js
- TestDataModeSelection
- regression
- docs_site/__main__.py
- HTTPMethod
- gitflow-sync.yml
- test_page.py
- TestLoad
- regression/test_phrases.py
- driver/session.py
- wiki-sync
- accept
- Maria-Cacau-Contagem/maria_cacau/core/error/errors.py
- flat
- with
- .call
- AppCoordinator
- MatchTests
- regression-accept.yml
- steps
- FileCipher
- AuthUseCase
- environment.py
- Section
- shared/test_report.py
- InstallerRecordTests
- session_dir
- accept
- run-id
- Path
- RecorderTests
- Frases que o teste entende
- ids
- check
- SettingsController
- read
- clean_config
- payments/service.py
- resolution.py
- UseCaseSpy
- DayModel
- write
- summary/presentation/test_controller.py
- maria_cacau/features/home/sub_features/summary/domain/models.py
- winapp.py
- maria_cacau/features/home/sub_features/delivery/presentation/controller.py
- World
- main
- patches
- Delivery
- TestUnitIsolationNetwork
- test_constants.py

## God Nodes (most connected - your core abstractions)
1. `DriverError` - 128 edges
2. `BackendSpy` - 116 edges
3. `UpdatesScreen` - 105 edges
4. `SettingsScreen` - 98 edges
5. `_Harness` - 80 edges
6. `FakeServer` - 79 edges
7. `SecurityStorage` - 78 edges
8. `ProductsScreen` - 78 edges
9. `UpdateStatusModel` - 76 edges
10. `UpdatesDataSource` - 69 edges

## Surprising Connections (you probably didn't know these)
- `_tracked_init()` --uses--> `StorageIndex`  [INFERRED]
  tests/support/isolation.py → maria_cacau/core/storage/_index.py
- `Estrutura` --references--> `DriverError`  [INFERRED]
  tools/driver/README.md → tools/driver/protocol.py
- `main()` --calls--> `AppCoordinator`  [INFERRED]
  maria_cacau/__main__.py → /Users/kings/Documents/GitHub/Maria-Cacau-Contagem/maria_cacau/app/coordinator.py
- `main()` --uses--> `MainWindow`  [INFERRED]
  tools/driver/runner.py → maria_cacau/app/window.py
- `TestReadAppInfo` --uses--> `AppChannel`  [INFERRED]
  tests/unit/core/test_app_info.py → maria_cacau/core/app_info.py

## Import Cycles
- 2-file cycle: `tests/regression/steps/__init__.py -> tests/regression/steps/deliveries.py -> tests/regression/steps/__init__.py`
- 2-file cycle: `tests/regression/steps/__init__.py -> tests/regression/steps/common.py -> tests/regression/steps/__init__.py`
- 2-file cycle: `tests/regression/steps/__init__.py -> tests/regression/steps/meta.py -> tests/regression/steps/__init__.py`
- 2-file cycle: `tests/regression/steps/__init__.py -> tests/regression/steps/opening.py -> tests/regression/steps/__init__.py`
- 2-file cycle: `tests/regression/steps/__init__.py -> tests/regression/steps/products.py -> tests/regression/steps/__init__.py`
- 2-file cycle: `tests/regression/steps/__init__.py -> tests/regression/steps/settings.py -> tests/regression/steps/__init__.py`
- 2-file cycle: `maria_cacau/core/network/__init__.py -> maria_cacau/core/network/_client.py -> maria_cacau/core/network/__init__.py`
- 3-file cycle: `/Users/kings/Documents/GitHub/Maria-Cacau-Contagem/maria_cacau/backend/data_source/__init__.py -> /Users/kings/Documents/GitHub/Maria-Cacau-Contagem/maria_cacau/backend/data_source/_google_sheets.py -> /Users/kings/Documents/GitHub/Maria-Cacau-Contagem/maria_cacau/backend/data_source/_viewmodel.py -> /Users/kings/Documents/GitHub/Maria-Cacau-Contagem/maria_cacau/backend/data_source/__init__.py`
- 3-file cycle: `tests/regression/steps/__init__.py -> tests/regression/steps/deliveries.py -> tests/regression/steps/common.py -> tests/regression/steps/__init__.py`
- 3-file cycle: `tests/regression/steps/__init__.py -> tests/regression/steps/meta.py -> tests/regression/steps/common.py -> tests/regression/steps/__init__.py`
- 3-file cycle: `tests/regression/steps/__init__.py -> tests/regression/steps/products.py -> tests/regression/steps/common.py -> tests/regression/steps/__init__.py`

## Communities (364 total, 165 thin omitted)

### Community 0 - "data_source/errors/_errors.py"
Cohesion: 0.10
Nodes (20): ApiQuotaExceededError, ApiUnexpectedResponseError, CredentialsFileCorruptedError, CredentialsFileNotFoundError, CredentialsFormatError, CredentialsSaveError, DataSourceError, DataSourceNotReadyError (+12 more)

### Community 1 - "Maria-Cacau-Contagem/maria_cacau/features/home/sub_features/delivery/domain/models.py"
Cohesion: 0.05
Nodes (14): CpfValidationResult, DeliveriesSummary, DeliveryModel, DeliveryViewData, PendentOrder, CpfValidationSignals, DeliverySignals, SummarySignals (+6 more)

### Community 2 - "DriverError"
Cohesion: 0.06
Nodes (3): TestRealRunnerStart, TestRunnerIsolation, DriverError

### Community 3 - "SecurityStorage"
Cohesion: 0.06
Nodes (13): StorageLocation, SecurityStorage, snapshot(), _in_file(), _in_keychain(), _indexed(), TestSecurityStorageCleanAll, TestSecurityStorageDelete (+5 more)

### Community 4 - "Maria-Cacau-Contagem/maria_cacau/core/network/api.py"
Cohesion: 0.05
Nodes (14): BackendServer, API, entity(), clear_override(), configure(), get_client(), override(), HTTPRequestError (+6 more)

### Community 5 - "BackgroundTasks"
Cohesion: 0.04
Nodes (13): BackgroundTasks, AuthViewModel, BusyTasks, prepared(), prepare(), _AlwaysBusy, _Gate, isolated_registry() (+5 more)

### Community 6 - "content.py"
Cohesion: 0.14
Nodes (7): site(), load(), picture(), Picture, Site, _write_sources(), render()

### Community 7 - ".log"
Cohesion: 0.06
Nodes (9): DSDialog, DSDialogIcon, DSDialogModel, DSComboBox, DSLabel, asset(), DeliveryController, SummaryController (+1 more)

### Community 8 - "_Harness"
Cohesion: 0.02
Nodes (21): UpdateCancelledError, FeatureEvents, UpdateOfferModel, UpdateState, UpdateStatusModel, TestUpdateStateFailureText, TestUpdateStatusFailed, TestUpdateStatusFooterVisible (+13 more)

### Community 9 - "shared/models.py"
Cohesion: 0.17
Nodes (10): Address, Customer, Customization, Delivery, Event, Financial, Order, PaymentItem (+2 more)

### Community 10 - "DataSourceProtocol"
Cohesion: 0.09
Nodes (5): AuthService, DataSourceProtocol, remove_sheet(), select_sheet(), SheetService

### Community 12 - "parse_version"
Cohesion: 0.25
Nodes (3): _parse_release(), parse_version(), TestParseVersion

### Community 13 - "Enum"
Cohesion: 0.15
Nodes (7): DSButtonState, AppEvent, _Observability, Services, FeatureEvents, NetworkEvent, track()

### Community 14 - "json"
Cohesion: 0.04
Nodes (26): dictionary(), read_json(), references(), Context, decide(), file_sha256(), installer_record(), job() (+18 more)

### Community 15 - "DSChart"
Cohesion: 0.21
Nodes (3): DSChartType, DSChart, _short_label()

### Community 16 - "LogSpy"
Cohesion: 0.09
Nodes (10): handle_uncaught(), install(), LogSpy, _app(), log(), popups(), _raised(), TestHandleUncaught (+2 more)

### Community 17 - "from_response"
Cohesion: 0.07
Nodes (18): DeliveriesAPI, OrdersSummaryAPI, path(), PaymentsPendentAPI, DeliveriesMapper, ErrorMapper, from_response(), OrdersSummaryMapper (+10 more)

### Community 32 - "RecordingClient"
Cohesion: 0.06
Nodes (15): clear_override(), configure(), get_client(), override(), NetworkNotConfiguredError, RecordingClient, pytest_collection_modifyitems(), Item (+7 more)

### Community 41 - "SummaryView"
Cohesion: 0.19
Nodes (4): _current_week(), _make_groups_layout(), _make_groups_page(), SummaryView

### Community 55 - "DriverWindow"
Cohesion: 0.07
Nodes (17): DriverWindow, _lines(), TestDescribe, window(), TestLocate, window(), dialog_title(), find() (+9 more)

### Community 65 - "StorageIndex"
Cohesion: 0.10
Nodes (6): StorageIndex, _to_location(), TestStorageIndexLoad, TestStorageIndexWrite, TestUnitIsolationIndexCreatedInside, TestRealStorageReads

### Community 66 - "screens/updates.py"
Cohesion: 0.16
Nodes (7): DeliveriesId, MetaId, SettingsId, SidebarId, StatusBarId, SidebarItem, Screen

### Community 67 - "support/updates.py"
Cohesion: 0.05
Nodes (19): AppChannel, AppInfo, UpdateError, UpdateVerificationError, InstallUpdateUseCase, InstallOutcome, fake_app_info(), zip_of() (+11 more)

### Community 69 - "BackendSpy"
Cohesion: 0.08
Nodes (14): AuthRepository, BackendSpy, service_account(), write_json(), _nothing_saved(), _save_meta(), _saved_credentials(), _saved_meta() (+6 more)

### Community 70 - "Driver"
Cohesion: 0.08
Nodes (7): TestRealShotInTheApp, Driver, answer(), run(), settled(), _editor(), describe()

### Community 72 - "test_file.py"
Cohesion: 0.10
Nodes (7): StorageEvent, ExplodingCipher, FixedOutputCipher, ReversingCipher, TestFileStorageDecryptFailure, TestFileStorageLegacyMigration, TestFileStorageLogs

### Community 73 - "world.py"
Cohesion: 0.10
Nodes (16): copiado(), dia_fora(), _lines(), maiusculas(), outro_espec(), _scenario_period(), soma_produtos(), _units() (+8 more)

### Community 74 - "re"
Cohesion: 0.14
Nodes (9): pairs(), register(), _dress(), _icon(), _list(), _table(), _wrap_items(), inline() (+1 more)

### Community 75 - "MetaConversionUseCase"
Cohesion: 0.12
Nodes (5): MetaConversionUseCase, seed_meta_credentials(), TestMetaConversionUseCaseConnect, TestMetaConversionUseCaseSend, TestMetaConversionUseCaseShopDay

### Community 76 - "strings.py"
Cohesion: 0.07
Nodes (7): _EventBus, AuthSignals, SettingsSignals, SheetsSignals, fitted_width(), UpdatesInstallingDialog, UpdatesWaitingDialog

### Community 77 - "with"
Cohesion: 0.05
Nodes (38): permissions, secrets, uses, with, default, description, required, type (+30 more)

### Community 78 - "summary/domain/use_case.py"
Cohesion: 0.14
Nodes (5): _build_report(), _products_lines(), SummaryUseCase, _to_sorted_counts(), SummaryViewModel

### Community 79 - "SettingsUseCase"
Cohesion: 0.08
Nodes (11): CertificateModel, CertificateRowModel, LinkCheck, LinkCheckModel, SettingsScreenModel, SheetRowModel, SettingsUseCase, _save_certificate() (+3 more)

### Community 80 - "Traffic"
Cohesion: 0.09
Nodes (5): asset(), Entry, Origin, Rule, Traffic

### Community 81 - "maria_cacau/core/network/__init__.py"
Cohesion: 0.04
Nodes (15): API, ErrorMessages, HTTPRequestError, HTTPResponseError, NetworkError, DeliveriesAPI, PaymentsPendentAPI, Responsabilidade das classes (+7 more)

### Community 82 - "bump"
Cohesion: 0.10
Nodes (20): description, options, required, type, bump, jobs, pr-release, name (+12 more)

### Community 83 - "MetaScreen"
Cohesion: 0.05
Nodes (17): payment_label(), sent_label(), today(), TestMetaData, TestMetaFailures, TestMetaQuery, TestMetaSend, DataField (+9 more)

### Community 84 - "call"
Cohesion: 0.08
Nodes (11): ConnectAuthAPI, DisconnectAuthAPI, RemoveSheetAPI, SelectSheetAPI, AuthRepository, _extract_sheet_id(), SheetsRepository, AppInitUseCase (+3 more)

### Community 85 - "test_actions.py"
Cohesion: 0.10
Nodes (16): driver(), replies(), Replies, send(), TestDriverClick, next_command(), TestDriverPress, TestDriverRead (+8 more)

### Community 86 - "unexpected_error"
Cohesion: 0.12
Nodes (3): SheetsUseCase, unexpected_error(), SheetsViewModel

### Community 87 - "steps/common.py"
Cohesion: 0.10
Nodes (6): date_mask(), mask(), barra(), botao(), pedidos_em_dias(), _pieces()

### Community 88 - "KeychainStorage"
Cohesion: 0.08
Nodes (7): AppEnvironment, KeychainStorage, _set_platform_backend(), BackendDouble, TestKeychainStorage, TestKeychainStoragePlatformChoice, TestRealStorageKeychain

### Community 89 - "Maria-Cacau-Contagem/maria_cacau/backend/data_source/sheet_mapper.py"
Cohesion: 0.14
Nodes (6): PaymentCols, ProductCols, SheetCols, SheetTabs, ErrorMessages, HTTPMethod

### Community 90 - "deliveries/service.py"
Cohesion: 0.10
Nodes (7): DeliveriesRepository, get_deliveries(), DeliveriesMapper, DeliveriesService, to_response(), ErrorModel, get_orders()

### Community 91 - "StatusBarController"
Cohesion: 0.14
Nodes (3): StatusBarState, StatusBarController, StatusBarView

### Community 92 - "pre-merge.yml"
Cohesion: 0.14
Nodes (13): permissions, secrets, uses, jobs, evidence, name, on, workflow_dispatch (+5 more)

### Community 93 - "FakeServer"
Cohesion: 0.03
Nodes (27): UpdatesDataSource, UpdatesRepository, ReleaseModel, UpdatesUseCase, FakeResponse, FakeServer, manifest_of(), release_for() (+19 more)

### Community 94 - "http_response"
Cohesion: 0.07
Nodes (12): OrderMapper, MetaConversionRepository, ClientStub, http_response(), body(), TestOrderMapper, signals(), TestMetaConversionRepositoryErrors (+4 more)

### Community 95 - "ProductsScreen"
Cohesion: 0.07
Nodes (15): ProductsId, ProductsTab, TestOpen, _offline(), TestProductsQuery, week_result(), TestProductsSum, TestProductsTabs (+7 more)

### Community 96 - "Patches"
Cohesion: 0.15
Nodes (6): token_reads(), FakeClient, installed(), TestRealSheets, Patches, install()

### Community 97 - "Recorder"
Cohesion: 0.07
Nodes (12): Clock, clock(), durations(), nearest(), recorder(), screen(), Screen, TestRecorderErrors (+4 more)

### Community 98 - "test_missing_help.py"
Cohesion: 0.16
Nodes (7): app(), _errors(), _site(), TestGoneCodes, TestMissingHelp, Page, ErrorGroup

### Community 99 - "test_traffic.py"
Cohesion: 0.08
Nodes (14): CallSpy, method(), DataSourceStub, FailingClient, GatedClient, json_response(), get(), make() (+6 more)

### Community 100 - "success"
Cohesion: 0.15
Nodes (4): flask_route_exists(), _method(), _path(), success()

### Community 101 - "HTTPResponse"
Cohesion: 0.06
Nodes (11): HTTPClientContract, LocalClient, NetworkEvent, track(), HTTPRequest, HTTPResponse, ClockStub, TestLocalClient (+3 more)

### Community 103 - "conversion_order"
Cohesion: 0.12
Nodes (5): days_ago(), conversion_order(), TestConversionOrderModelLastName, TestConversionOrderModelPaymentDay, TestConversionOrderModelState

### Community 104 - "attributes"
Cohesion: 0.12
Nodes (16): description, label, options, placeholder, value, body, attributes, id (+8 more)

### Community 105 - ".test_success_saves_the_moment"
Cohesion: 0.08
Nodes (3): TestUpdatesRepositoryLastCheck, server(), TestUpdatesUseCaseLastCheck

### Community 106 - ".get_by_date"
Cohesion: 0.17
Nodes (8): handle_backend_error(), handle_data_source_error(), handle_unexpected_error(), DeliveriesSummary, DeliveryTypeCount, BackendError, generic_mapper(), translate()

### Community 107 - "QueryGate"
Cohesion: 0.19
Nodes (5): busy_query(), installer(), Launch, QueryGate, release_source()

### Community 108 - "build_environment"
Cohesion: 0.16
Nodes (7): session_dir(), TestIsolationEnvironment, TestIsolationViolations, install_locks(), build_environment(), home_path(), violations()

### Community 109 - "test_driver_evidence.py"
Cohesion: 0.15
Nodes (12): driver(), make_driver(), replies(), Replies, send(), TestAnswerFileCommand, save(), refuse() (+4 more)

### Community 110 - ".set"
Cohesion: 0.19
Nodes (3): Base, Owner, TestPatches

### Community 112 - "driver/cli.py"
Cohesion: 0.11
Nodes (26): _action_text(), _body_argument(), _body_text(), _detail_text(), _directory(), _guard_path(), _headers_text(), _indent() (+18 more)

### Community 113 - "with"
Cohesion: 0.05
Nodes (37): secrets, uses, with, default, description, options, required, type (+29 more)

### Community 114 - "install"
Cohesion: 0.15
Nodes (3): installed(), install(), _no_keychain()

### Community 115 - "source/controller.py"
Cohesion: 0.08
Nodes (9): HomeController, HomeFeaturesModel, HomeView, SidebarItemModel, SidebarScreen, SidebarController, make_sidebar_items(), SidebarView (+1 more)

### Community 117 - "Path"
Cohesion: 0.12
Nodes (9): launched(), stop(), TestOpenWithSource, TestSource, worktree(), check(), missing(), resolve() (+1 more)

### Community 118 - "PendingInstall"
Cohesion: 0.11
Nodes (5): PendingInstall, _now(), _running(), TestPendingInstallRecord, TestPendingInstallResolve

### Community 119 - "SettingsScreen"
Cohesion: 0.08
Nodes (6): link(), _in_use_bar(), TestSheets, settings(), SettingsScreen, SheetRow

### Community 120 - "StatusBarController"
Cohesion: 0.13
Nodes (3): StatusBarState, StatusBarController, StatusBarView

### Community 121 - "steps/settings.py"
Cohesion: 0.04
Nodes (51): click_point(), open_screen(), paste_into(), wait_dialog(), account_file(), certificate_rows(), close_the_window(), connect() (+43 more)

### Community 122 - "code-standardize.yml"
Cohesion: 0.12
Nodes (15): jobs, standardize, name, on, push, workflow_dispatch, permissions, contents (+7 more)

### Community 124 - "MonkeyPatch"
Cohesion: 0.09
Nodes (8): _Process, temp_root(), TestRealCli, open_session(), popen(), TestRealRunnerChecks, sandbox_active(), _check_isolation()

### Community 125 - "test_setup.py"
Cohesion: 0.11
Nodes (7): TestCertificate, empty_app(), TestSetup, write_certificate(), write_invalid_certificate(), Certificate, OpenDialog

### Community 127 - "NetworkCommands"
Cohesion: 0.09
Nodes (15): RequestSignals, Collected, Dialogs, dialogs(), settler(), signals(), TestRequestTracker, TestSettler (+7 more)

### Community 128 - ".get_by_period"
Cohesion: 0.24
Nodes (3): _cast_numeric(), OrdersSummaryRepository, _to_dataframe()

### Community 129 - "connect"
Cohesion: 0.07
Nodes (6): connect(), DSButton, DSGroupBox, DSLoadingHandler, DeliveryView, DSTextView

### Community 130 - "CacheStorage"
Cohesion: 0.05
Nodes (18): CacheStorage, StorageKey, InvalidCertificateFileError, InvalidMetaCredentialsError, NoCachedCredentialsError, clear_meta_credentials(), seed_storage(), install_backend() (+10 more)

### Community 131 - "steps/meta.py"
Cohesion: 0.05
Nodes (49): today(), current_screen(), can_send(), note(), notice(), open_meta(), search(), send() (+41 more)

### Community 132 - "engine/cli.py"
Cohesion: 0.33
Nodes (7): accept_job(), main(), phrases_job(), result_job(), selftest(), validate_job(), verdict_job()

### Community 133 - "GoogleSheetsDataSource"
Cohesion: 0.10
Nodes (8): GoogleSheetsDataSource, _fix_prod4(), normalize(), _rename_at(), _rename_keys(), SheetNormalizer, fetch(), _SheetsViewModel

### Community 134 - "CpfValidationView"
Cohesion: 0.09
Nodes (5): DSDateInput, DSTextInput, CpfValidationController, CpfValidationView, SheetCreateView

### Community 136 - "is_signed"
Cohesion: 0.07
Nodes (6): is_signed(), _matches(), _release_key(), TestIsSigned, TestPublicKeys, TestPublishedManifest

### Community 137 - "RegistrationTests"
Cohesion: 0.24
Nodes (4): RegistrationTests, register(), register(), register()

### Community 138 - "result"
Cohesion: 0.40
Nodes (3): needs(), ResultTests, result()

### Community 139 - "SummaryViewModel"
Cohesion: 0.33
Nodes (3): ProductsViewData, _products_lines(), SummaryViewModel

### Community 140 - "check"
Cohesion: 0.33
Nodes (3): TestRealNetworkRules, check(), NetworkRefusedError

### Community 142 - "with"
Cohesion: 0.06
Nodes (36): cancel-in-progress, group, name, url, ref, jobs, site, name (+28 more)

### Community 143 - "describe.py"
Cohesion: 0.09
Nodes (17): TestElement, date_text(), _describe(), visit(), _flags(), _input(), _key(), label_text() (+9 more)

### Community 144 - "steps/products.py"
Cohesion: 0.05
Nodes (37): cards(), choose_file(), clear_clipboard(), click_named(), click_ring(), clipboard_text(), copied(), day_groups() (+29 more)

### Community 145 - "Command"
Cohesion: 0.06
Nodes (23): FakeLaunch, install(), TestProtocol, session(), run(), directory(), handler(), Handler (+15 more)

### Community 146 - "policies"
Cohesion: 0.25
Nodes (7): policies, actions/*, Kings-Platform/*, Maria-Cacau/*, rules, unpinned-uses, config

### Community 147 - "Dictionary"
Cohesion: 0.15
Nodes (4): Dictionary, derive(), build(), PlanTests

### Community 150 - "pull_request_template.md"
Cohesion: 0.29
Nodes (6): Ajustes feitos, Como testar, Evidências, Infos, Notas para o review, Overview

### Community 151 - "OrderModel"
Cohesion: 0.09
Nodes (8): OrderModel, SpySummaryRepository, _order(), _summarize(), TestSummaryUseCaseDays, TestSummaryUseCaseProducts, TestSummaryUseCaseReport, TestSummaryUseCaseStats

### Community 152 - "DeliveriesScreen"
Cohesion: 0.15
Nodes (6): _offline(), TestDeliveriesQuery, pendent_day(), TestDeliveriesSummary, DeliveriesScreen, Pendency

### Community 153 - "main"
Cohesion: 0.14
Nodes (7): Calls, calls(), detail(), entry(), TestCli, TestCliNetwork, main()

### Community 154 - "Maria Cacau — App"
Cohesion: 0.33
Nodes (5): Autor, Como rodar, Gerar executável, Maria Cacau — App, Plataforma e Requisitos

### Community 157 - "AppInitUseCase"
Cohesion: 0.09
Nodes (7): AppEvent, AppInitUseCase, seed_certificate(), backend(), TestAppInitUseCaseConnectionFailure, TestAppInitUseCaseOpening, backend()

### Community 158 - "start"
Cohesion: 0.10
Nodes (9): source(), FakeBus, FakeWindow, start(), Start, TestRunnerFileWindows, TestRunnerOutputGuard, TestRunnerSource (+1 more)

### Community 161 - "OrdersRepository"
Cohesion: 0.09
Nodes (11): Services, OrdersRepository, SummaryRepository, failing(), MockHTTPClient, raw_response(), RequestSignals, signals() (+3 more)

### Community 163 - "screen_of"
Cohesion: 0.13
Nodes (4): screen_of(), TestMetaConversionUseCaseNote, TestMetaConversionUseCaseNotice, TestMetaConversionUseCaseRows

### Community 165 - "ParsingTests"
Cohesion: 0.18
Nodes (7): scenario_text(), block(), page(), ParsingTests, call(), call(), call()

### Community 168 - "MetaConversionView"
Cohesion: 0.16
Nodes (3): ConversionNoticeModel, ConversionScreenModel, MetaConversionView

### Community 170 - "reports.py"
Cohesion: 0.06
Nodes (26): format_brl(), DeliveriesMapper, PaymentsMapper, CarrierRowModel, DeliveriesSummary, DeliveryCount, DeliveryModel, DeliveryStatsModel (+18 more)

### Community 173 - "test_real_meta.py"
Cohesion: 0.25
Nodes (3): TestRealMeta, MetaSendRefusedError, _refuse()

### Community 178 - "test_real_network.py"
Cohesion: 0.11
Nodes (5): prepared(), sent(), transport(), TestRealNetworkInstalled, install()

### Community 179 - "unit/test_isolation.py"
Cohesion: 0.05
Nodes (17): AppSession, MemoryKeyring, _data_files(), _data_source_state(), isolated_state(), _replace_data_files(), _tracked_init(), block_system_keychain() (+9 more)

### Community 183 - "test_network.py"
Cohesion: 0.13
Nodes (9): commands(), hit(), replies(), Replies, TestCall, execute(), TestFlaskRouteExists, TestRequestsAndRequest (+1 more)

### Community 184 - "tests/conftest.py"
Cohesion: 0.08
Nodes (16): yesterday_evening(), TestUpdatesSettings, pytest_collection_modifyitems(), connect_fault(), meta_events(), meta_fault(), sheet_fault(), dialog_guard() (+8 more)

### Community 188 - "addon.py"
Cohesion: 0.22
Nodes (9): a1_to_rowcol(), answer(), control(), grid(), jwt_is_signed_by_the_fake_account(), log(), read_range(), Simulation (+1 more)

### Community 189 - "SaveDialog"
Cohesion: 0.06
Nodes (9): save_text_file(), TestDeliveriesReport, TestProductsReport, SaveDialog, TestSaveTextFile, _Setup, TestReportControllerMixinClearAndError, TestReportControllerMixinCopy (+1 more)

### Community 190 - "Path"
Cohesion: 0.15
Nodes (4): TestInstallLocks, TestRealFolder, check_real_folder(), install_locks()

### Community 200 - "mask_value"
Cohesion: 0.11
Nodes (10): TestMaskRaw, TestMaskValue, TestSecretNames, TestWholeBody, hides_whole_body(), is_secret_name(), mask_body(), mask_mapping() (+2 more)

### Community 202 - "job"
Cohesion: 0.04
Nodes (20): accept(), AcceptError, run_origin(), render(), shape(), github_fetch(), write(), decide() (+12 more)

### Community 204 - "FileStorage"
Cohesion: 0.08
Nodes (6): FileStorage, TestFileStorageCleanAll, TestFileStorageDefaultCipherOnWindows, TestFileStorageDelete, TestFileStorageEncryptedFormat, TestFileStorageSaveRetrieve

### Community 205 - "steps/deliveries.py"
Cohesion: 0.06
Nodes (30): cards(), chart(), consult(), copy_report(), open_deliveries(), pending_rows(), query_day(), cards_barras() (+22 more)

### Community 206 - "App"
Cohesion: 0.07
Nodes (6): App, reads_value(), install(), kill_app(), timed(), until()

### Community 207 - "evidence.py"
Cohesion: 0.09
Nodes (15): bundle(), data_uri(), fill(), image_names(), reading_order(), report(), script_json(), style() (+7 more)

### Community 209 - "refuse_output"
Cohesion: 0.18
Nodes (6): real_dir(), TestOutputGuardOutside, TestOutputGuardRealFolder, TestOutputGuardRepository, enclosing_repository(), refuse_output()

### Community 210 - "phrases.py"
Cohesion: 0.11
Nodes (10): choice(), _compile(), score(), register(), Pattern, PhraseError, Type, UnknownPhrase (+2 more)

### Community 212 - "Simulation"
Cohesion: 0.06
Nodes (5): _resolve_environment(), Simulation, TestEnvironmentDataDir, TestEnvironmentDiscard, TestEnvironmentResolve

### Community 213 - "pipeline"
Cohesion: 0.10
Nodes (19): jobs, pipeline, name, on, pull_request, permissions, actions, contents (+11 more)

### Community 214 - "Overlay"
Cohesion: 0.19
Nodes (4): base(), TestOverlay, _check(), Overlay

### Community 222 - ".reopen_app"
Cohesion: 0.12
Nodes (3): failed_twice(), TestUpdatesDownload, TestUpdatesFailures

### Community 226 - "engine/overlay.py"
Cohesion: 0.11
Nodes (9): caption_bar(), compose(), font(), mark_click(), Recorder, resize(), scaled_center(), to_palette() (+1 more)

### Community 228 - "meta_conversion/domain/use_case.py"
Cohesion: 0.14
Nodes (14): ConversionOrderModel, ConversionRowModel, ConversionState, MetaStatus, NoticeLevel, _build_screen(), _data_row(), _data_rows() (+6 more)

### Community 230 - "UpdatesController"
Cohesion: 0.08
Nodes (8): InstallNotAppliedError, UpdatesController, TimerSpy, _controller(), _Footer, popups(), TestUpdatesControllerInstallNotApplied, _Window

### Community 232 - "_read_app_info"
Cohesion: 0.23
Nodes (4): _read_app_info(), _raw(), TestReadAppInfo, _use_file()

### Community 233 - "app-tests/steps/__init__.py"
Cohesion: 0.09
Nodes (20): cards(), open_products(), query(), set_period(), status(), table_rows(), total_geral(), abrir() (+12 more)

### Community 234 - "TestSecurityStorageIndexedKeychainUnavailable"
Cohesion: 0.16
Nodes (3): TestSecurityStorageIndexedKeychainUnavailable, TestSecurityStorageWithoutKeychain, fail()

### Community 237 - "load_errors"
Cohesion: 0.14
Nodes (5): _error(), TestErrorMessage, TestLoad, ErrorMessage, load_errors()

### Community 281 - "test_handlers.py"
Cohesion: 0.12
Nodes (23): deliveries(), Ctx, deliveries_report(), dictionary(), products_report(), run(), test_a_day_is_left_out_only_when_the_sheet_has_orders_on_it(), test_a_sum_without_a_period_in_the_scenario_is_refused() (+15 more)

### Community 282 - "Calls"
Cohesion: 0.14
Nodes (7): Calls, calls(), frames(), TestAnswerFileCommand, TestClipboardAndCompare, TestRecordCommand, TestRecordInRealMode

### Community 283 - "ProductRowModel"
Cohesion: 0.17
Nodes (5): OrdersSummaryMapper, ProductRowModel, _payload(), TestOrdersSummaryMapper, TestProductRowModel

### Community 284 - "recheck"
Cohesion: 0.12
Nodes (15): jobs, recheck, name, on, pull_request, permissions, actions, contents (+7 more)

### Community 286 - "test_real_sheets.py"
Cohesion: 0.14
Nodes (6): FakeHttp, RealModeRefusedError, SheetWriteRefusedError, install(), request(), _refuse_write()

### Community 287 - "Path"
Cohesion: 0.09
Nodes (4): TestCacheStorageCleanAll, TestCacheStorageDelete, TestCacheStorageRoot, TestCacheStorageSaveRetrieve

### Community 288 - "delivery/presentation/test_controller.py"
Cohesion: 0.21
Nodes (4): _controller(), log(), TestDeliveryControllerQueryLog, _View

### Community 290 - "system.py"
Cohesion: 0.15
Nodes (6): TestHelp, Browser, browser(), clipboard(), open_dialog(), save_dialog()

### Community 291 - "settings/presentation/test_controller.py"
Cohesion: 0.11
Nodes (5): FeatureEvents, FeatureEvents, setup(), TestSettingsControllerErrors, _View

### Community 292 - "driver"
Cohesion: 0.17
Nodes (11): Antes e depois, Comandos, Dados reais, só para leitura, driver, Estrutura, Evidência: GIF, janelas de arquivo e antes e depois, Exemplo, GIF (+3 more)

### Community 293 - "SheetsRepository"
Cohesion: 0.04
Nodes (22): SelectSheetAPI, _extract_sheet_id(), SheetsRepository, SheetModel, SheetsUseCase, SheetsViewModel, seed_sheets(), _saved() (+14 more)

### Community 294 - "ValidateTests"
Cohesion: 0.23
Nodes (3): run(), ValidateTests, write_run()

### Community 296 - "ReleaseSource"
Cohesion: 0.07
Nodes (3): TestUpdatesOpen, ReleaseSource, _Response

### Community 297 - "._section"
Cohesion: 0.14
Nodes (5): Content, _one_line(), _split(), Step, macro()

### Community 298 - "policies"
Cohesion: 0.20
Nodes (9): policies, actions/*, Kings-Platform/*, Maria-Cacau/*, rules, self-repository, unpinned-uses, disable (+1 more)

### Community 299 - "UpdatesScreen"
Cohesion: 0.10
Nodes (5): UpdatesId, download_ready(), TestUpdatesInstall, UpdatesScreen, Installer

### Community 304 - "judge"
Cohesion: 0.19
Nodes (7): fetch(), judge(), PremergeError, wait(), JudgeTests, run(), WaitTests

### Community 305 - "opening.py"
Cohesion: 0.10
Nodes (12): status(), abrir(), autenticada(), certificado_ilegivel(), _configured(), erro_vazio(), janela_usavel(), padrao() (+4 more)

### Community 306 - "test_helpers.py"
Cohesion: 0.06
Nodes (11): _decimal(), format_datetime(), format_relative_datetime(), format_size_progress(), machine_zone(), TestFormatBrl, TestFormatDatetime, TestFormatInt (+3 more)

### Community 330 - "AppCoordinator"
Cohesion: 0.07
Nodes (10): AppCoordinator, MainWindow, find_main_window(), main_window(), CallCounter, launched(), run(), TestAppCoordinatorLaunch (+2 more)

### Community 333 - "AuthController"
Cohesion: 0.11
Nodes (4): AuthUseCase, AuthController, AuthView, AuthViewModel

### Community 342 - "notion.py"
Cohesion: 0.19
Nodes (11): api_call(), call(), explain(), normalize(), order_key(), plain(), read_all(), scenario_from_page() (+3 more)

### Community 343 - "PageReader"
Cohesion: 0.13
Nodes (10): load(), build(), TestLoadNews, build(), load_news(), Novelty, Version, _version() (+2 more)

### Community 344 - "ErrorModel"
Cohesion: 0.05
Nodes (16): AppError, certificado_limpo(), certificado_ok(), http_error(), planilha_conectada(), planilha_ok(), unexpected_error(), ErrorModel (+8 more)

### Community 345 - "RunWithFakeAppTests"
Cohesion: 0.16
Nodes (3): covered(), RunWithFakeAppTests, problems()

### Community 348 - "reading.py"
Cohesion: 0.15
Nodes (10): compact(), crop(), find_words(), has_badge(), ocr_rows(), ocr_words(), pixels(), read_label_count_pairs() (+2 more)

### Community 349 - "test_main.py"
Cohesion: 0.15
Nodes (5): main(), launched(), test_app_name_is_the_one_the_installer_knows(), test_other_platforms_create_no_mutex(), test_windows_creates_the_mutex_the_installer_waits_on()

### Community 350 - "site.js"
Cohesion: 0.16
Nodes (20): element(), filter, filterErrors(), findPages(), header, IGNORED, mark(), matches() (+12 more)

### Community 351 - "TestDataModeSelection"
Cohesion: 0.11
Nodes (7): TestDataMode, TestDataModeSelection, environment(), prepare_data(), real_data_dir(), real_dir_of(), violations()

### Community 352 - "regression"
Cohesion: 0.09
Nodes (21): jobs, regression, name, on, pull_request, permissions, checks, contents (+13 more)

### Community 353 - "docs_site/__main__.py"
Cohesion: 0.07
Nodes (16): folders(), TestBrokenLinks, TestUnfinished, broken_links(), _codes(), gone_codes(), _Links, missing_help() (+8 more)

### Community 354 - "HTTPMethod"
Cohesion: 0.07
Nodes (7): HTTPMethod, ConnectAuthAPI, ConnectMetaAPI, DisconnectAuthAPI, DisconnectMetaAPI, RemoveSheetAPI, open_app_with()

### Community 355 - "gitflow-sync.yml"
Cohesion: 0.18
Nodes (10): secrets, uses, jobs, gitflow-sync, name, on, push, permissions (+2 more)

### Community 356 - "test_page.py"
Cohesion: 0.17
Nodes (5): read(), TestBlocks, TestErrors, TestLook, TestSections

### Community 361 - "regression/test_phrases.py"
Cohesion: 0.13
Nodes (6): Ctx, dictionary(), run_given(), test_a_given_that_states_data_is_checked_against_the_fake_sheet(), test_a_line_is_matched_whole_so_extra_text_is_an_unknown_phrase(), test_singular_plural_and_lists_of_any_length_are_the_same_phrase_with_other_values()

### Community 362 - "driver/session.py"
Cohesion: 0.04
Nodes (36): install_tools(), FakeProcess, launch(), temp_root(), TestOpenSession, TestSessionState, TestRealLifecycle, call_in_thread() (+28 more)

### Community 363 - "wiki-sync"
Cohesion: 0.12
Nodes (15): jobs, wiki-sync, name, on, pull_request, permissions, contents, types (+7 more)

### Community 364 - "accept"
Cohesion: 0.22
Nodes (4): accept(), AcceptJobTests, opener(), run_dir()

### Community 365 - "Maria-Cacau-Contagem/maria_cacau/core/error/errors.py"
Cohesion: 0.18
Nodes (5): AppError, certificado_limpo(), certificado_ok(), planilha_conectada(), planilha_ok()

### Community 367 - "with"
Cohesion: 0.17
Nodes (12): with, baselines, client-id, github-token, message, name, path, private-key (+4 more)

### Community 368 - ".call"
Cohesion: 0.24
Nodes (3): http(), Opener, TransportTests

### Community 371 - "regression-accept.yml"
Cohesion: 0.20
Nodes (9): concurrency, cancel-in-progress, group, env, PYTHONUTF8, REFERENCES_DIR, TESTS_DIR, name (+1 more)

### Community 372 - "steps"
Cohesion: 0.20
Nodes (10): steps, GH_TOKEN, HEAD_REF, IDS, RUN_DIR, RUN_ID, env, id (+2 more)

### Community 373 - "FileCipher"
Cohesion: 0.08
Nodes (8): default_cipher(), DPAPICipher, FileCipher, PlainCipher, TestDefaultCipher, TestDPAPICipher, TestFileCipher, TestPlainCipher

### Community 374 - "AuthUseCase"
Cohesion: 0.10
Nodes (8): AuthUseCase, write_bytes(), backend(), TestAuthUseCaseClear, TestAuthUseCaseConfigure, TestAuthUseCaseConfigureOverExisting, TestAuthUseCaseConfigureRestoresSheet, TestAuthUseCaseMeta

### Community 375 - "environment.py"
Cohesion: 0.05
Nodes (22): _discard(), _resolve_data_dir(), compare_files(), diff_image(), mask_array(), metrics(), ComposeTests, red_pixels() (+14 more)

### Community 377 - "shared/test_report.py"
Cohesion: 0.14
Nodes (4): SpyReportView, _Controller, _Event, setup()

### Community 380 - "accept"
Cohesion: 0.29
Nodes (7): name, permissions, runs-on, jobs, accept, actions, contents

### Community 381 - "run-id"
Cohesion: 0.29
Nodes (7): run-id, on, workflow_dispatch, description, required, type, inputs

### Community 382 - "Path"
Cohesion: 0.09
Nodes (13): TestIsolationSandbox, quoted(), TestRealIsolation, canary_path(), prepare_directories(), _quote(), real_homes(), _same() (+5 more)

### Community 384 - "Frases que o teste entende"
Cohesion: 0.33
Nodes (5): Dado (o ponto de partida), Então (o que a tela mostra), Frases que o teste entende, Quando (o que a pessoa faz), Tipos de valor

### Community 386 - "ids"
Cohesion: 0.40
Nodes (5): default, description, required, type, ids

### Community 387 - "check"
Cohesion: 0.20
Nodes (3): check(), markdown(), promises()

### Community 389 - "read"
Cohesion: 0.28
Nodes (4): NotionError, read(), denied(), ScenariosTests

### Community 396 - "payments/service.py"
Cohesion: 0.10
Nodes (6): _cast_numeric(), PaymentsRepository, _to_dataframe(), get_payments_pendent(), PaymentsMapper, PaymentsService

### Community 397 - "resolution.py"
Cohesion: 0.57
Nodes (4): DEVMODE, main(), modes(), size()

### Community 398 - "UseCaseSpy"
Cohesion: 0.08
Nodes (5): UpdatesSignals, DeferredExecutor, frozen_now(), InstallUseCaseSpy, UseCaseSpy

### Community 399 - "DayModel"
Cohesion: 0.20
Nodes (7): DayModel, _make_day_band(), _make_day_group(), _make_group_header(), _make_group_table(), _make_order_group(), TestDayModel

### Community 400 - "write"
Cohesion: 0.29
Nodes (3): frame(), TestWrite, write()

### Community 401 - "summary/presentation/test_controller.py"
Cohesion: 0.19
Nodes (4): _controller(), log(), TestSummaryControllerQueryLog, _View

### Community 403 - "maria_cacau/features/home/sub_features/summary/domain/models.py"
Cohesion: 0.27
Nodes (3): format_int(), SummaryStatsModel, TestSummaryStatsModel

### Community 404 - "winapp.py"
Cohesion: 0.17
Nodes (4): save(), TestCompare, compare(), _open()

### Community 410 - "maria_cacau/features/home/sub_features/delivery/presentation/controller.py"
Cohesion: 0.07
Nodes (9): FeatureEvents, DeliverySignals, DeliveryController, FeatureEvents, SummarySignals, SummaryController, ReportControllerMixin, _ReportResult (+1 more)

### Community 413 - "World"
Cohesion: 0.15
Nodes (4): World, one_line_scenario(), SnapAndClaimTests, toy()

### Community 415 - "main"
Cohesion: 0.12
Nodes (12): gated(), files(), answers(), original(), TestFileAnswers, Answered, FileAnswers, answer() (+4 more)

### Community 417 - "Delivery"
Cohesion: 0.40
Nodes (4): Arquitetura, Delivery, Fluxo de erro, Fluxo principal

## Knowledge Gaps
- **1 isolated node(s):** `maria-cacau`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 2698 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **165 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `DriverError` connect `DriverError` to `write`, `Command`, `winapp.py`, `main`, `start`, `main`, `driver`, `DriverWindow`, `test_network.py`, `Path`, `Driver`, `refuse_output`, `test_actions.py`, `Recorder`, `success`, `driver/session.py`, `build_environment`, `test_driver_evidence.py`, `driver/cli.py`, `Path`, `MonkeyPatch`, `NetworkCommands`?**
  _High betweenness centrality (0.033) - this node is a cross-community bridge._
- **Are the 41 inferred relationships involving `DriverError` (e.g. with `TestDriverPress` and `Calls`) actually correct?**
  _`DriverError` has 41 INFERRED edges - model-reasoned connections that need verification._
- **What connects `maria-cacau` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `data_source/errors/_errors.py` be split into smaller, more focused modules?**
  _Cohesion score 0.09615384615384616 - nodes in this community are weakly interconnected._
- **Why does `main()` connect `test_main.py` to `LogSpy`, `AppCoordinator`, `AppCoordinator`, `AuthController`?**
  _High betweenness centrality (0.024) - this node is a cross-community bridge._
- **Are the 29 inferred relationships involving `BackendSpy` (e.g. with `backend()` and `TestAuthRepositoryClear`) actually correct?**
  _`BackendSpy` has 29 INFERRED edges - model-reasoned connections that need verification._
- **Should `Maria-Cacau-Contagem/maria_cacau/features/home/sub_features/delivery/domain/models.py` be split into smaller, more focused modules?**
  _Cohesion score 0.05323653962492438 - nodes in this community are weakly interconnected._