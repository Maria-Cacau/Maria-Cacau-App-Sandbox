# Graph Report - Maria-Cacau-App-Sandbox  (2026-12-10)

## Corpus Check
- 197 files · ~15,969 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 9 file(s) not represented in the graph (top: (none) 7, .icns 1, .ico 1)

## Summary
- 1938 nodes · 3582 edges · 171 communities (74 shown, 97 thin omitted)
- Extraction: 87% EXTRACTED · 13% INFERRED · 0% AMBIGUOUS · INFERRED: 482 edges (avg confidence: 0.86)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `6285cd9a`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Maria-Cacau-Contagem/maria_cacau/backend/data_source/errors/_errors.py
- Maria-Cacau-Contagem/maria_cacau/features/cpf_validation/presentation/controller.py
- BackendError
- AuthController
- Maria-Cacau-Contagem/maria_cacau/core/network/api.py
- call
- API
- .log
- DSButton
- Maria-Cacau-Contagem/maria_cacau/backend/features/orders/shared/models.py
- DataSourceProtocol
- StatusBarController
- AppCoordinator
- Enum
- SheetCreateView
- DSChart
- .get_by_period
- Maria-Cacau-Contagem/maria_cacau/core/error/errors.py
- SecurityStorage
- AppSession
- Maria-Cacau-Contagem/maria_cacau/backend/utils/numbers.py
- maria_cacau/features/home/sub_features/delivery/data/repository.py
- dataclasses
- StatusBarController
- CpfValidationController
- properties
- SheetsController
- maria_cacau/design_system/components/__init__.py
- pyqt6_qtwidgets
- OrderMapper
- SheetModel
- maria_cacau/backend/data_source/__init__.py
- deliveries/response/schema.json
- maria_cacau/backend/features/orders/subfeatures/payments/service.py
- API
- DSChart
- maria_cacau/features/home/sub_features/summary/data/repository.py
- Maria-Cacau-Contagem/maria_cacau/features/home/sub_features/summary/domain/models.py
- maria_cacau/features/auth/presentation/controller.py
- summary/service.py
- HTTPResponseError
- clear-cache
- bump
- unexpected_error
- clear-cache
- maria_cacau/app/coordinator.py
- AuthRepository
- .pre_login
- Maria-Cacau-Contagem/maria_cacau/features/home/sub_features/delivery/domain/models.py
- DataSourceError
- DSButton
- ErrorModel
- DataSourceProtocol
- SheetsRepository
- Maria-Cacau-Contagem/maria_cacau/backend/data_source/sheet_mapper.py
- attributes
- GoogleSheetsDataSource
- maria_cacau/features/home/sub_features/summary/presentation/viewmodel.py
- maria_cacau/backend/data_source/errors/_errors.py
- from_response
- StorageHandler
- HTTPResponse
- DeliveryView
- SummaryController
- maria_cacau/backend/_server.py
- SummaryView
- code-standardize.yml
- DeliveryView
- _utils.py
- maria_cacau/core/error/__init__.py
- _SheetsViewModel
- Maria-Cacau-Contagem/maria_cacau/backend/data_source/_normalizer.py
- _SheetsGuard
- payments/response/schema.json
- Maria-Cacau-Contagem/maria_cacau/core/network/_errors.py
- Maria-Cacau-Contagem/maria_cacau/backend/features/orders/subfeatures/deliveries/service.py
- maria_cacau/features/auth/data/repository.py
- maria_cacau/core/network/__init__.py
- SecurityStorage
- Maria-Cacau-Contagem/maria_cacau/backend/features/orders/subfeatures/payments/service.py
- CpfValidationView
- DSDialog
- _handler.py
- .get_by_date
- utils/__init__.py
- AuthUseCase
- Maria-Cacau-Contagem/maria_cacau/core/network/_config.py
- SummaryView
- CacheStorage
- Maria-Cacau-Contagem/maria_cacau/core/network/_observability.py
- GoogleSheetsDataSource
- bus.py
- Maria-Cacau-Contagem/maria_cacau/backend/features/orders/subfeatures/payments/repository.py
- Maria-Cacau-Contagem/maria_cacau/core/storage/handler.py
- connect
- to_response
- CacheStorage
- Maria-Cacau-Contagem/maria_cacau/features/status_bar/domain/state.py
- Backend
- maria_cacau/core/network/_observability.py
- _SheetsViewModel
- DSTextInput
- DSLabel
- DSTextView
- Maria Cacau — App
- DSComboBox
- DSGroupBox
- AppInitUseCase
- deliveries/response/example.json
- Summary
- Maria-Cacau-Contagem/maria_cacau/design_system/components/buttons/states.py
- payments/response/example.json
- maria_cacau/features/home/sub_features/summary/domain/signals.py
- HomeFeaturesModel
- maria-cacau

## God Nodes (most connected - your core abstractions)
1. `SheetModel` - 29 edges
2. `ErrorModel` - 27 edges
3. `DataSourceError` - 24 edges
4. `OrderMapper` - 24 edges
5. `HTTPResponse` - 24 edges
6. `SheetsController` - 23 edges
7. `API` - 21 edges
8. `DSChart` - 20 edges
9. `DataSourceError` - 20 edges
10. `SummaryView` - 19 edges

## Surprising Connections (you probably didn't know these)
- `main()` --calls--> `AppCoordinator`  [INFERRED]
  maria_cacau/__main__.py → /Users/kings/Documents/GitHub/Maria-Cacau-Contagem/maria_cacau/app/coordinator.py
- `Responsabilidade das classes` --references--> `ErrorModel`  [INFERRED]
  maria_cacau/features/home/sub_features/delivery/README.md → maria_cacau/core/error/models.py
- `Responsabilidade das classes` --references--> `ErrorModel`  [INFERRED]
  maria_cacau/features/home/sub_features/summary/README.md → maria_cacau/core/error/models.py
- `Responsabilidade das classes` --references--> `DeliveryView`  [INFERRED]
  maria_cacau/features/home/sub_features/delivery/README.md → maria_cacau/features/home/sub_features/delivery/presentation/view.py
- `Responsabilidade das classes` --references--> `OrdersSummaryAPI`  [INFERRED]
  maria_cacau/features/home/sub_features/summary/README.md → maria_cacau/features/home/sub_features/summary/data/apis.py

## Import Cycles
- 2-file cycle: `maria_cacau/core/network/__init__.py -> maria_cacau/core/network/_client.py -> maria_cacau/core/network/__init__.py`
- 2-file cycle: `maria_cacau/backend/data_source/__init__.py -> maria_cacau/backend/data_source/_google_sheets.py -> maria_cacau/backend/data_source/__init__.py`
- 3-file cycle: `maria_cacau/backend/data_source/__init__.py -> maria_cacau/backend/data_source/_google_sheets.py -> maria_cacau/backend/data_source/_viewmodel.py -> maria_cacau/backend/data_source/__init__.py`
- 3-file cycle: `/Users/kings/Documents/GitHub/Maria-Cacau-Contagem/maria_cacau/backend/data_source/__init__.py -> /Users/kings/Documents/GitHub/Maria-Cacau-Contagem/maria_cacau/backend/data_source/_google_sheets.py -> /Users/kings/Documents/GitHub/Maria-Cacau-Contagem/maria_cacau/backend/data_source/_viewmodel.py -> /Users/kings/Documents/GitHub/Maria-Cacau-Contagem/maria_cacau/backend/data_source/__init__.py`

## Communities (171 total, 97 thin omitted)

### Community 0 - "Maria-Cacau-Contagem/maria_cacau/backend/data_source/errors/_errors.py"
Cohesion: 0.10
Nodes (19): ApiQuotaExceededError, ApiUnexpectedResponseError, CredentialsFileCorruptedError, CredentialsFileNotFoundError, CredentialsFormatError, CredentialsSaveError, DataSourceError, DataSourceNotReadyError (+11 more)

### Community 1 - "Maria-Cacau-Contagem/maria_cacau/features/cpf_validation/presentation/controller.py"
Cohesion: 0.12
Nodes (7): CpfValidationResult, CpfValidationSignals, DeliverySignals, SummarySignals, CpfValidationUseCase, _is_valid_cpf(), CpfValidationViewModel

### Community 2 - "BackendError"
Cohesion: 0.26
Nodes (6): handle_backend_error(), handle_data_source_error(), handle_unexpected_error(), BackendError, generic_mapper(), translate()

### Community 3 - "AuthController"
Cohesion: 0.17
Nodes (3): AuthController, AuthView, AuthViewModel

### Community 4 - "Maria-Cacau-Contagem/maria_cacau/core/network/api.py"
Cohesion: 0.19
Nodes (3): API, HTTPMethod, HTTPRequest

### Community 5 - "call"
Cohesion: 0.15
Nodes (8): RemoveSheetAPI, SelectSheetAPI, _extract_sheet_id(), SheetsRepository, SheetModel, call(), entity(), HTTPResponse

### Community 6 - "API"
Cohesion: 0.12
Nodes (6): DeliveriesAPI, OrdersSummaryAPI, path(), PaymentsPendentAPI, OrdersRepository, SummaryRepository

### Community 9 - "Maria-Cacau-Contagem/maria_cacau/backend/features/orders/shared/models.py"
Cohesion: 0.17
Nodes (10): Address, Customer, Customization, Delivery, Event, Financial, Order, PaymentItem (+2 more)

### Community 10 - "DataSourceProtocol"
Cohesion: 0.07
Nodes (5): AuthService, DataSourceProtocol, remove_sheet(), select_sheet(), SheetService

### Community 12 - "AppCoordinator"
Cohesion: 0.17
Nodes (3): AppCoordinator, MainWindow, BackendServer

### Community 13 - "Enum"
Cohesion: 0.27
Nodes (4): DSDialogIcon, DSDialogModel, Services, FeatureEvents

### Community 15 - "DSChart"
Cohesion: 0.21
Nodes (3): DSChartType, DSChart, _short_label()

### Community 16 - ".get_by_period"
Cohesion: 0.24
Nodes (3): _cast_numeric(), OrdersSummaryRepository, _to_dataframe()

### Community 17 - "Maria-Cacau-Contagem/maria_cacau/core/error/errors.py"
Cohesion: 0.17
Nodes (5): AppError, certificado_limpo(), certificado_ok(), planilha_conectada(), planilha_ok()

### Community 32 - "maria_cacau/features/home/sub_features/delivery/data/repository.py"
Cohesion: 0.06
Nodes (22): Services, DeliveriesAPI, PaymentsPendentAPI, DeliveriesMapper, ErrorMapper, PaymentsMapper, OrdersRepository, FeatureEvents (+14 more)

### Community 41 - "dataclasses"
Cohesion: 0.06
Nodes (12): connect(), disconnect(), AuthService, DeliveriesSummary, DeliveryTypeCount, DeliveriesRepository, get_deliveries(), DeliveriesMapper (+4 more)

### Community 55 - "StatusBarController"
Cohesion: 0.08
Nodes (7): MenuHandler, MainWindow, HomeController, HomeFeaturesModel, HomeView, StatusBarController, StatusBarView

### Community 65 - "CpfValidationController"
Cohesion: 0.08
Nodes (13): FeatureEvents, CpfValidationResult, CpfValidationSignals, CpfValidationUseCase, _is_valid_cpf(), CpfValidationController, CpfValidationView, CpfValidationViewModel (+5 more)

### Community 66 - "properties"
Cohesion: 0.06
Nodes (34): $ref, $ref, $ref, $ref, $ref, type, items, minItems (+26 more)

### Community 67 - "SheetsController"
Cohesion: 0.09
Nodes (3): SheetsController, SheetCreateView, SheetsMenuView

### Community 68 - "maria_cacau/design_system/components/__init__.py"
Cohesion: 0.10
Nodes (8): DSDialog, DSDialogIcon, DSDialogModel, DSComboBox, DSGroupBox, DSLabel, DSTextView, asset()

### Community 69 - "pyqt6_qtwidgets"
Cohesion: 0.13
Nodes (4): DSDateInput, DSTextInput, FeatureEvents, SheetsSignals

### Community 70 - "OrderMapper"
Cohesion: 0.23
Nodes (11): OrderMapper, Address, Customer, Customization, Delivery, Event, Financial, Order (+3 more)

### Community 71 - "SheetModel"
Cohesion: 0.15
Nodes (4): unexpected_error(), SheetModel, SheetsUseCase, SheetsViewModel

### Community 72 - "maria_cacau/backend/data_source/__init__.py"
Cohesion: 0.15
Nodes (4): PaymentCols, ProductCols, SheetCols, SheetTabs

### Community 73 - "deliveries/response/schema.json"
Cohesion: 0.08
Nodes (23): minimum, type, items, type, properties, required, type, properties (+15 more)

### Community 74 - "maria_cacau/backend/features/orders/subfeatures/payments/service.py"
Cohesion: 0.12
Nodes (4): PaymentsRepository, get_payments_pendent(), PaymentsMapper, PaymentsService

### Community 75 - "API"
Cohesion: 0.14
Nodes (4): API, HTTPMethod, DisconnectAuthAPI, RemoveSheetAPI

### Community 76 - "DSChart"
Cohesion: 0.16
Nodes (3): DSChartType, DSChart, _short_label()

### Community 77 - "maria_cacau/features/home/sub_features/summary/data/repository.py"
Cohesion: 0.19
Nodes (7): OrdersSummaryAPI, ErrorMapper, OrdersSummaryMapper, SummaryRepository, OrderDetail, ProductCount, _to_sorted_counts()

### Community 78 - "Maria-Cacau-Contagem/maria_cacau/features/home/sub_features/summary/domain/models.py"
Cohesion: 0.13
Nodes (7): DaySummary, ProductCount, ProductsSummary, ProductsViewData, view_title(), _products_lines(), SummaryViewModel

### Community 79 - "maria_cacau/features/auth/presentation/controller.py"
Cohesion: 0.12
Nodes (4): FeatureEvents, AuthSignals, AuthController, AuthView

### Community 80 - "summary/service.py"
Cohesion: 0.13
Nodes (4): OrdersSummaryRepository, get_orders(), OrdersMapper, OrdersService

### Community 81 - "HTTPResponseError"
Cohesion: 0.11
Nodes (6): get_client(), ErrorMessages, HTTPRequestError, HTTPResponseError, NetworkError, NetworkNotConfiguredError

### Community 82 - "clear-cache"
Cohesion: 0.09
Nodes (21): uses, with, default, description, required, type, clear-cache, jobs (+13 more)

### Community 83 - "bump"
Cohesion: 0.09
Nodes (21): description, options, required, type, bump, jobs, pr-release, name (+13 more)

### Community 84 - "unexpected_error"
Cohesion: 0.12
Nodes (3): SheetsUseCase, unexpected_error(), SheetsViewModel

### Community 85 - "clear-cache"
Cohesion: 0.10
Nodes (20): uses, with, default, description, required, type, clear-cache, jobs (+12 more)

### Community 86 - "maria_cacau/app/coordinator.py"
Cohesion: 0.14
Nodes (4): AppCoordinator, AppEvent, _Observability, main()

### Community 87 - "AuthRepository"
Cohesion: 0.13
Nodes (3): AuthRepository, AuthUseCase, AuthViewModel

### Community 88 - ".pre_login"
Cohesion: 0.14
Nodes (4): ConnectAuthAPI, DisconnectAuthAPI, AuthRepository, AppInitUseCase

### Community 89 - "Maria-Cacau-Contagem/maria_cacau/features/home/sub_features/delivery/domain/models.py"
Cohesion: 0.15
Nodes (6): DeliveriesSummary, DeliveryCount, DeliveryModel, DeliveryViewData, DeliveryUseCase, DeliveryViewModel

### Community 90 - "DataSourceError"
Cohesion: 0.15
Nodes (12): ApiQuotaExceededError, ApiUnexpectedResponseError, DataSourceError, NetworkTimeoutError, PrewarmFailedError, SheetAccessDeniedError, SheetNotFoundError, TokenExpiredError (+4 more)

### Community 91 - "DSButton"
Cohesion: 0.15
Nodes (3): DSButton, DSButtonState, DSLoadingHandler

### Community 92 - "ErrorModel"
Cohesion: 0.15
Nodes (3): http_error(), ErrorModel, NoCachedCredentialsError

### Community 94 - "SheetsRepository"
Cohesion: 0.23
Nodes (4): AppSession, SelectSheetAPI, _extract_sheet_id(), SheetsRepository

### Community 95 - "Maria-Cacau-Contagem/maria_cacau/backend/data_source/sheet_mapper.py"
Cohesion: 0.15
Nodes (5): PaymentCols, ProductCols, SheetCols, SheetTabs, ErrorMessages

### Community 96 - "attributes"
Cohesion: 0.12
Nodes (16): description, label, options, placeholder, value, body, attributes, id (+8 more)

### Community 98 - "maria_cacau/features/home/sub_features/summary/presentation/viewmodel.py"
Cohesion: 0.26
Nodes (7): DaySummary, ProductsSummary, ProductsViewData, SummaryUseCase, _products_lines(), SummaryViewModel, Responsabilidade das classes

### Community 99 - "maria_cacau/backend/data_source/errors/_errors.py"
Cohesion: 0.17
Nodes (6): CredentialsFileCorruptedError, CredentialsFormatError, DataSourceNotReadyError, InvalidCredentialsError, NetworkUnavailableError, check_connection()

### Community 100 - "from_response"
Cohesion: 0.15
Nodes (9): DeliveriesMapper, ErrorMapper, from_response(), OrdersSummaryMapper, PaymentsMapper, NoCachedCredentialsError, OrderDetail, PendentOrder (+1 more)

### Community 102 - "HTTPResponse"
Cohesion: 0.23
Nodes (6): Como funciona, BackendServer, HTTPClientContract, LocalClient, HTTPRequest, HTTPResponse

### Community 105 - "maria_cacau/backend/_server.py"
Cohesion: 0.29
Nodes (6): BackendError, generic_mapper(), translate(), handle_backend_error(), handle_data_source_error(), handle_unexpected_error()

### Community 107 - "code-standardize.yml"
Cohesion: 0.14
Nodes (13): jobs, standardize, name, on, push, workflow_dispatch, permissions, contents (+5 more)

### Community 109 - "_utils.py"
Cohesion: 0.19
Nodes (5): date_range(), DateFormat, to_datetime(), to_dicts(), to_ranges()

### Community 110 - "maria_cacau/core/error/__init__.py"
Cohesion: 0.25
Nodes (5): AppError, certificado_limpo(), certificado_ok(), planilha_conectada(), planilha_ok()

### Community 112 - "Maria-Cacau-Contagem/maria_cacau/backend/data_source/_normalizer.py"
Cohesion: 0.21
Nodes (7): _fix_prod4(), normalize(), _rename_at(), _rename_keys(), SheetNormalizer, fetch(), UnexpectedSheetStructureError

### Community 113 - "_SheetsGuard"
Cohesion: 0.15
Nodes (5): CredentialsFileNotFoundError, CredentialsSaveError, InvalidDateFormatError, SheetIdInvalidError, _SheetsGuard

### Community 114 - "payments/response/schema.json"
Cohesion: 0.15
Nodes (12): $ref, items, type, properties, orders, total, required, $schema (+4 more)

### Community 115 - "Maria-Cacau-Contagem/maria_cacau/core/network/_errors.py"
Cohesion: 0.22
Nodes (4): HTTPRequestError, HTTPResponseError, NetworkError, NetworkNotConfiguredError

### Community 116 - "Maria-Cacau-Contagem/maria_cacau/backend/features/orders/subfeatures/deliveries/service.py"
Cohesion: 0.20
Nodes (4): DeliveriesSummary, DeliveryTypeCount, DeliveriesMapper, DeliveriesService

### Community 118 - "maria_cacau/core/network/__init__.py"
Cohesion: 0.24
Nodes (3): clear_override(), configure(), override()

### Community 120 - "Maria-Cacau-Contagem/maria_cacau/backend/features/orders/subfeatures/payments/service.py"
Cohesion: 0.18
Nodes (3): get_payments_pendent(), PaymentsMapper, PaymentsService

### Community 123 - "_handler.py"
Cohesion: 0.20
Nodes (3): InvalidDateRangeError, _is_valid_date(), normalize_date()

### Community 125 - "utils/__init__.py"
Cohesion: 0.27
Nodes (3): DateFormat, to_datetime(), normalize_decimal()

### Community 127 - "Maria-Cacau-Contagem/maria_cacau/core/network/_config.py"
Cohesion: 0.20
Nodes (4): clear_override(), configure(), get_client(), override()

### Community 130 - "Maria-Cacau-Contagem/maria_cacau/core/network/_observability.py"
Cohesion: 0.22
Nodes (4): AppEvent, _Observability, NetworkEvent, track()

### Community 133 - "Maria-Cacau-Contagem/maria_cacau/backend/features/orders/subfeatures/payments/repository.py"
Cohesion: 0.28
Nodes (3): _cast_numeric(), PaymentsRepository, _to_dataframe()

### Community 136 - "to_response"
Cohesion: 0.29
Nodes (3): get_deliveries(), to_response(), get_orders()

### Community 139 - "Backend"
Cohesion: 0.29
Nodes (6): Auth — `/auth`, Backend, Erros, Orders — `/orders`, Rotas disponíveis, Sheet — `/sheet`

### Community 145 - "Maria Cacau — App"
Cohesion: 0.33
Nodes (5): Autor, Como rodar, Gerar executável, Maria Cacau — App, Plataforma e Requisitos

### Community 149 - "deliveries/response/example.json"
Cohesion: 0.40
Nodes (4): deliveries, $schema, total, unique

### Community 150 - "Summary"
Cohesion: 0.40
Nodes (4): Arquitetura, Fluxo de erro, Fluxo principal, Summary

### Community 152 - "payments/response/example.json"
Cohesion: 0.50
Nodes (3): orders, $schema, total

## Knowledge Gaps
- **1 isolated node(s):** `maria-cacau`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 640 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **97 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `DSDialog` connect `DSDialog` to `SummaryView`, `AuthController`, `DeliveryView`, `Enum`?**
  _High betweenness centrality (0.034) - this node is a cross-community bridge._
- **Are the 4 inferred relationships involving `SheetModel` (e.g. with `SheetsRepository` and `SheetsUseCase`) actually correct?**
  _`SheetModel` has 4 INFERRED edges - model-reasoned connections that need verification._
- **What connects `maria-cacau` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Maria-Cacau-Contagem/maria_cacau/backend/data_source/errors/_errors.py` be split into smaller, more focused modules?**
  _Cohesion score 0.10099573257467995 - nodes in this community are weakly interconnected._
- **Why does `call()` connect `call` to `Maria-Cacau-Contagem/maria_cacau/core/network/api.py`, `API`, `Maria-Cacau-Contagem/maria_cacau/core/network/_errors.py`, `.pre_login`, `Maria-Cacau-Contagem/maria_cacau/core/network/_config.py`?**
  _High betweenness centrality (0.033) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `ErrorModel` (e.g. with `Responsabilidade das classes` and `Responsabilidade das classes`) actually correct?**
  _`ErrorModel` has 2 INFERRED edges - model-reasoned connections that need verification._
- **Should `Maria-Cacau-Contagem/maria_cacau/features/cpf_validation/presentation/controller.py` be split into smaller, more focused modules?**
  _Cohesion score 0.11857707509881422 - nodes in this community are weakly interconnected._