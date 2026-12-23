# Graph Report - MC-Backend  (2026-12-22)

## Corpus Check
- 193 files · ~48,136 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 6 file(s) not represented in the graph (top: (none) 4, .toml 1, .typed 1)

## Summary
- 2409 nodes · 4912 edges · 145 communities (86 shown, 59 thin omitted)
- Extraction: 89% EXTRACTED · 11% INFERRED · 0% AMBIGUOUS · INFERRED: 525 edges (avg confidence: 0.9)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `5d5a890d`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- delete_sheet
- MetaCredentials
- access.py
- OrdersRepository
- maria_cacau_backend/data_source/__init__.py
- publish
- split_city_state
- _SheetsViewModel
- mapper.py
- test_connection_flow.py
- properties
- GoogleSheetsDataSource
- address/test_repository.py
- DeliveriesSummary
- DataSourceSpy
- deliveries/response/schema.json
- pipeline
- standardize
- DataSourceProtocol
- bump
- user_data
- recheck
- list/schema.json
- payments/response/schema.json
- address/response/example.json
- policies
- item/example.json
- address
- financial
- pull_request_template.md
- customer
- delivery
- receiver
- MC-Backend
- rules
- customization
- item/schema.json
- deliveries/response/example.json
- list/example.json
- payments/response/example.json
- test_import.py
- meta
- maria-cacau-backend
- test_server.py
- .send
- GraphResponse
- SheetBuilder
- CallSpy
- ViaCepGetSpy
- _row
- ViaCepRepository
- BackendError
- address/service.py
- fake_viacep_get
- payload.py
- build_user_data
- MetaService
- TestOrderMapperProductsNote
- _product
- conftest.py
- .to_model
- parametrize
- TestViaCepRepositoryTransport
- payments/service.py
- ObserverSpy
- orders/test_service.py
- test_openapi.py
- _FakeWorksheet
- test_utils.py
- MockDataSource
- Reader
- maria_cacau_backend/testing/__init__.py
- .normalize
- _sheets.py
- current_api_usage
- orders/route.py
- state_from_zip
- data_source/errors/_errors.py
- validate
- SheetSpy
- _utils.py
- conversion/service.py
- test_google_sheets.py
- RecordingVM
- build_event
- _google_sheets.py
- test_viacep.py
- normalizer.py
- test_sheet_mapper.py
- TestOrderMapperDelivery
- FakeSheet
- TestFetch
- parametrize
- normalize_phone
- BackendServer
- PostSpy
- sheet_order
- payments/test_repository.py
- sheet/orders.py
- _meta_orders.py
- test_access.py
- frozen_datetime
- main
- pytest
- TestGuardStorageContexts
- TestConversionErrors
- TestOrderMapperFinancial
- .test_authentication_failures
- TestMetaRepositoryErrors
- maria_cacau_backend/utils/__init__.py
- test_text.py
- test_payload.py
- test_handler.py
- _run
- generator.py
- TestMetaRepositoryCredentials
- TestUpdateOrder
- FakeClient
- MetaRepository

## God Nodes (most connected - your core abstractions)
1. `ViaCepGetSpy` - 60 edges
2. `SheetBuilder` - 46 edges
3. `SheetSpy` - 44 edges
4. `_row()` - 41 edges
5. `MetaRepository` - 40 edges
6. `CallSpy` - 40 edges
7. `ViaCepResponse` - 40 edges
8. `GoogleSheetsDataSource` - 38 edges
9. `MockDataSource` - 38 edges
10. `view_model()` - 35 edges

## Surprising Connections (you probably didn't know these)
- `get_address()` --calls--> `HTTPRequest`  [INFERRED]
  tests/features/address/test_route.py → src/maria_cacau_backend/_http.py
- `connect()` --calls--> `HTTPRequest`  [INFERRED]
  tests/features/meta/test_connection_flow.py → src/maria_cacau_backend/_http.py
- `disconnect()` --calls--> `HTTPRequest`  [INFERRED]
  tests/features/meta/test_connection_flow.py → src/maria_cacau_backend/_http.py
- `send_conversion()` --calls--> `HTTPRequest`  [INFERRED]
  tests/features/meta/test_connection_flow.py → src/maria_cacau_backend/_http.py
- `delete_meta()` --calls--> `HTTPRequest`  [INFERRED]
  tests/features/meta/test_route.py → src/maria_cacau_backend/_http.py

## Import Cycles
- 2-file cycle: `src/maria_cacau_backend/data_source/__init__.py -> src/maria_cacau_backend/data_source/_google_sheets.py -> src/maria_cacau_backend/data_source/__init__.py`
- 3-file cycle: `src/maria_cacau_backend/data_source/__init__.py -> src/maria_cacau_backend/data_source/_google_sheets.py -> src/maria_cacau_backend/data_source/_viewmodel.py -> src/maria_cacau_backend/data_source/__init__.py`

## Communities (145 total, 59 thin omitted)

### Community 1 - "MetaCredentials"
Cohesion: 0.13
Nodes (4): MetaCredentials, MetaSession, TestMetaRoutePut, TestMetaSession

### Community 2 - "access.py"
Cohesion: 0.16
Nodes (4): credentials(), _from_keychain(), SheetAccessError, _write_certificate()

### Community 4 - "maria_cacau_backend/data_source/__init__.py"
Cohesion: 0.14
Nodes (5): SheetNormalizer, PaymentCols, ProductCols, SheetCols, SheetTabs

### Community 5 - "publish"
Cohesion: 0.05
Nodes (44): needs, permissions, uses, with, release-type, jobs, api-docs, publish (+36 more)

### Community 6 - "split_city_state"
Cohesion: 0.21
Nodes (3): split_city_state(), strip_accents(), TestSplitCityState

### Community 7 - "_SheetsViewModel"
Cohesion: 0.13
Nodes (3): SheetColumnNotFoundError, normalize_order_number(), _SheetsViewModel

### Community 8 - "mapper.py"
Cohesion: 0.30
Nodes (11): Address, Customer, Customization, Delivery, Event, Financial, Meta, Order (+3 more)

### Community 9 - "test_connection_flow.py"
Cohesion: 0.15
Nodes (7): connect(), disconnect(), send_conversion(), sheet(), shop_clock(), TestMetaConnectionFlowWithoutSession, TestMetaConnectionFlowWithSession

### Community 10 - "properties"
Cohesion: 0.06
Nodes (31): additionalProperties, type, type, type, description, type, type, properties (+23 more)

### Community 12 - "address/test_repository.py"
Cohesion: 0.20
Nodes (3): AddressError, ZipLookupUnavailableError, _get()

### Community 13 - "DeliveriesSummary"
Cohesion: 0.08
Nodes (10): DeliveriesSummary, DeliveryTypeCount, DeliveriesRepository, get_deliveries(), DeliveriesMapper, DeliveriesService, TestDeliveriesRepository, _service() (+2 more)

### Community 14 - "DataSourceSpy"
Cohesion: 0.05
Nodes (12): connect(), disconnect(), AuthService, connect_meta(), disconnect_meta(), remove_sheet(), select_sheet(), SheetService (+4 more)

### Community 15 - "deliveries/response/schema.json"
Cohesion: 0.08
Nodes (23): minimum, type, items, type, properties, required, type, properties (+15 more)

### Community 16 - "pipeline"
Cohesion: 0.09
Nodes (22): jobs, pipeline, name, on, pull_request, permissions, actions, contents (+14 more)

### Community 17 - "standardize"
Cohesion: 0.09
Nodes (21): jobs, standardize, name, on, pull_request, push, workflow_dispatch, permissions (+13 more)

### Community 19 - "bump"
Cohesion: 0.10
Nodes (19): default, description, options, type, permissions, secrets, uses, with (+11 more)

### Community 20 - "user_data"
Cohesion: 0.11
Nodes (17): action_source, custom_data, currency, value, event_id, event_name, event_time, $schema (+9 more)

### Community 21 - "recheck"
Cohesion: 0.13
Nodes (14): jobs, recheck, name, on, pull_request, permissions, actions, pull-requests (+6 more)

### Community 22 - "list/schema.json"
Cohesion: 0.14
Nodes (13): description, $ref, items, type, properties, orders, total, required (+5 more)

### Community 23 - "payments/response/schema.json"
Cohesion: 0.14
Nodes (13): description, $ref, items, type, properties, orders, total, required (+5 more)

### Community 24 - "address/response/example.json"
Cohesion: 0.15
Nodes (12): area_code, city, complement, ibge_code, neighborhood, region, $schema, state (+4 more)

### Community 25 - "policies"
Cohesion: 0.20
Nodes (9): policies, actions/*, Kings-Platform/*, Maria-Cacau/*, rules, self-repository, unpinned-uses, disable (+1 more)

### Community 26 - "item/example.json"
Cohesion: 0.25
Nodes (7): number, products, products_note, $schema, source, status, tiny_code

### Community 27 - "address"
Cohesion: 0.25
Nodes (8): city, complement, neighborhood, number, state, street, zip, address

### Community 28 - "financial"
Cohesion: 0.25
Nodes (8): financial, amount_pendent, discount, pay_on_pickup, payments, shipping, subtotal, total

### Community 29 - "pull_request_template.md"
Cohesion: 0.29
Nodes (6): Ajustes feitos, Como testar, Evidências, Infos, Notas para o review, Overview

### Community 30 - "customer"
Cohesion: 0.33
Nodes (6): customer, cpf, email, name, phone, relationship

### Community 31 - "delivery"
Cohesion: 0.33
Nodes (6): delivery, date, factory_notes, motoboy_info, receiver_name, type

### Community 32 - "receiver"
Cohesion: 0.33
Nodes (6): date, type, receiver, event, gender, name

### Community 33 - "MC-Backend"
Cohesion: 0.20
Nodes (8): CI, Como rodar, Estrutura, MC-Backend, Conta e chave, Criar outra planilha, Planilha de teste, Refazer a conta de teste

### Community 34 - "rules"
Cohesion: 0.33
Nodes (5): extends, rules, info-license, no-server-example.com, operation-4xx-response

### Community 35 - "customization"
Cohesion: 0.40
Nodes (5): customization, box_art, box_name, label_name, label_theme

### Community 36 - "item/schema.json"
Cohesion: 0.40
Nodes (4): description, $ref, $schema, title

### Community 37 - "deliveries/response/example.json"
Cohesion: 0.40
Nodes (4): deliveries, $schema, total, unique

### Community 38 - "list/example.json"
Cohesion: 0.50
Nodes (3): orders, $schema, total

### Community 39 - "payments/response/example.json"
Cohesion: 0.50
Nodes (3): orders, $schema, total

### Community 41 - "meta"
Cohesion: 0.67
Nodes (3): meta, sent_at, status

### Community 45 - "GraphResponse"
Cohesion: 0.13
Nodes (5): post(), TestMetaRepositoryPostChoice, fake_post(), real_post(), GraphResponse

### Community 46 - "SheetBuilder"
Cohesion: 0.06
Nodes (6): grid(), TestFetch, TestFetchByOrderNumber, TestUpdateOrder, view_model(), SheetBuilder

### Community 47 - "CallSpy"
Cohesion: 0.08
Nodes (9): get(), ready_data_source(), Row, TestOrdersNotReady, TestOrdersRoute, TestOrdersSubfeatureRoutes, CallSpy, DataSourceStub (+1 more)

### Community 48 - "ViaCepGetSpy"
Cohesion: 0.08
Nodes (8): TestViaCepRepositoryUnavailable, get_address(), TestAddressRouteErrors, TestAddressRouteState, TestAddressRouteSuccess, install_viacep_spy(), ViaCepGetSpy, ViaCepResponse

### Community 49 - "_row"
Cohesion: 0.13
Nodes (3): _products(), _row(), TestOrderMapperOptionalFields

### Community 50 - "ViaCepRepository"
Cohesion: 0.11
Nodes (5): ZipNotFoundError, ViaCepRepository, city_body(), TestViaCepRepositoryCall, TestViaCepRepositoryResponse

### Community 51 - "BackendError"
Cohesion: 0.09
Nodes (9): BackendError, generic_mapper(), translate(), handle_backend_error(), handle_data_source_error(), handle_unexpected_error(), TestBackendErrorBody, TestGenericMapper (+1 more)

### Community 52 - "address/service.py"
Cohesion: 0.11
Nodes (9): InvalidZipError, ZipAddress, get_address(), AddressMapper, AddressService, _text(), TestAddressMapper, TestAddressServiceAddress (+1 more)

### Community 53 - "fake_viacep_get"
Cohesion: 0.11
Nodes (5): fail_next_viacep_get(), fake_viacep_get(), _FakeResponse, viacep_response(), TestFakeViaCepGet

### Community 54 - "payload.py"
Cohesion: 0.10
Nodes (4): event_id_from_order_number(), event_time_from_payment_date(), TestEventId, TestEventTime

### Community 55 - "build_user_data"
Cohesion: 0.14
Nodes (4): build_user_data(), sha(), TestBuildUserData, user_order()

### Community 56 - "MetaService"
Cohesion: 0.11
Nodes (5): CredentialsFormatError, _is_filled(), MetaService, TestMetaServiceConnect, TestMetaServiceDisconnect

### Community 59 - "conftest.py"
Cohesion: 0.14
Nodes (6): isolated_state(), meta_events(), meta_fault(), no_network(), observer(), viacep()

### Community 62 - "TestViaCepRepositoryTransport"
Cohesion: 0.19
Nodes (3): _AdapterSpy, real_response(), TestViaCepRepositoryTransport

### Community 63 - "payments/service.py"
Cohesion: 0.08
Nodes (7): PaymentsRepository, get_payments_pendent(), PaymentsMapper, PaymentsService, _service(), TestPaymentsMapper, TestPaymentsServicePendent

### Community 64 - "ObserverSpy"
Cohesion: 0.06
Nodes (9): AppEvent, _NoOpObserver, Observer, _Runtime, ObserverSpy, TestRuntime, TestRuntimeConfiguredByServer, TestBackendServerUsageLog (+1 more)

### Community 65 - "orders/test_service.py"
Cohesion: 0.18
Nodes (5): _row(), _service(), TestOrdersMapper, TestOrdersServiceByNumber, TestOrdersServiceByPeriod

### Community 66 - "test_openapi.py"
Cohesion: 0.12
Nodes (8): all_subclasses(), error_classes(), flask_routes(), spec(), spec_error_examples(), spec_routes(), TestSpecErrors, TestSpecRoutes

### Community 67 - "_FakeWorksheet"
Cohesion: 0.15
Nodes (5): raise_pending(), _FakeWorksheet, _trim(), CountingWorksheet, FailingWriteWorksheet

### Community 68 - "test_utils.py"
Cohesion: 0.11
Nodes (4): TestDateRange, TestNormalizeDate, TestToDatetime, TestToRanges

### Community 69 - "MockDataSource"
Cohesion: 0.14
Nodes (4): TestOrdersRepositoryNumber, TestOrdersRepositoryPeriod, _use(), MockDataSource

### Community 71 - "maria_cacau_backend/testing/__init__.py"
Cohesion: 0.14
Nodes (8): fail_next_connect(), fail_next_read(), fail_next_meta_post(), fake_meta_post(), _FakeResponse, meta_error_response(), received_meta_events(), reset_meta_post()

### Community 73 - "_sheets.py"
Cohesion: 0.16
Nodes (3): raise_pending_connect(), _FakeClient, _FakeSpreadsheet

### Community 74 - "current_api_usage"
Cohesion: 0.08
Nodes (11): ApiUsage, current_api_usage(), start_api_usage(), log_usage(), start_usage_tracking(), FakeHttpClient, fresh_context(), TestApiUsageLifecycle (+3 more)

### Community 75 - "orders/route.py"
Cohesion: 0.23
Nodes (4): check_connection(), get_order(), get_orders(), OrdersMapper

### Community 77 - "data_source/errors/_errors.py"
Cohesion: 0.09
Nodes (25): ApiQuotaExceededError, ApiUnexpectedResponseError, CredentialsFileCorruptedError, CredentialsFileNotFoundError, CredentialsSaveError, DataSourceError, DataSourceNotReadyError, InvalidCredentialsError (+17 more)

### Community 78 - "validate"
Cohesion: 0.18
Nodes (9): ConversionError, NoContactError, NoPaymentDateError, OrderIgnoredError, OutsideWindowError, ZeroTotalError, validate(), TestConversionServicePreconditions (+1 more)

### Community 79 - "SheetSpy"
Cohesion: 0.09
Nodes (10): ConversionService, configured(), logged(), order(), sheet(), shop_clock(), TestConversionServiceAlreadySent, TestConversionServiceMetaErrors (+2 more)

### Community 80 - "_utils.py"
Cohesion: 0.15
Nodes (7): date_range(), DateFormat, normalize_date(), normalize_header(), to_datetime(), to_dicts(), to_ranges()

### Community 81 - "conversion/service.py"
Cohesion: 0.11
Nodes (6): ConversionEvent, SheetStatus, ConversionRepository, sheet(), TestConversionRepositoryGetByNumber, TestConversionRepositoryMark

### Community 82 - "test_google_sheets.py"
Cohesion: 0.17
Nodes (5): ClientFactorySpies, no_prewarm(), source(), spies(), TestCreateClient

### Community 85 - "_google_sheets.py"
Cohesion: 0.10
Nodes (8): _create_client(), track_api_usage(), Environment, create_sheets_client(), FakeReply, FakeSession, TestSheetOpeningFailures, use_sheet()

### Community 86 - "test_viacep.py"
Cohesion: 0.15
Nodes (6): reset_faults(), reset_viacep_get(), _reset_doubles(), _BadBody, clean_faults(), TestResetViaCepGet

### Community 87 - "normalizer.py"
Cohesion: 0.17
Nodes (3): _hash(), normalize_zip(), TestNormalizeZip

### Community 88 - "test_sheet_mapper.py"
Cohesion: 0.10
Nodes (3): TestSheetCols, TestSheetConstants, TestSlotColumns

### Community 90 - "FakeSheet"
Cohesion: 0.14
Nodes (5): FakeSheet, FakeTab, TestDifferences, TestFill, fill()

### Community 94 - "BackendServer"
Cohesion: 0.12
Nodes (6): HTTPRequest, BackendServer, list_orders(), post_auth(), TestAuthRoute, TestSheetRoute

### Community 95 - "PostSpy"
Cohesion: 0.21
Nodes (3): configure(), TestMetaRepositorySendEvent, PostSpy

### Community 96 - "sheet_order"
Cohesion: 0.07
Nodes (7): TestValidateContact, TestValidateIgnored, TestValidateShopTimezone, TestValidateTotal, TestValidateWindow, days_ago(), sheet_order()

### Community 98 - "sheet/orders.py"
Cohesion: 0.15
Nodes (7): rows(), meta_rows(), column(), TestOrders, _extra(), grid(), table()

### Community 99 - "_meta_orders.py"
Cohesion: 0.35
Nodes (7): _meta_order(), _orders(), _paid(), _Item, _money(), _Order, _row()

### Community 100 - "test_access.py"
Cohesion: 0.23
Nodes (4): empty_keychain(), encoded(), TestConnect, TestCredentials

### Community 101 - "frozen_datetime"
Cohesion: 0.17
Nodes (3): frozen_datetime(), _load_at(), test_seven_days_old_order_is_still_valid_after_midnight()

### Community 102 - "main"
Cohesion: 0.16
Nodes (6): sheets(), TestCertificate, TestFillAndCheck, TestTable, sheet_ids(), main()

### Community 103 - "pytest"
Cohesion: 0.08
Nodes (8): HTTPMethod, HTTPResponse, BackendEvent, delete_meta(), put_meta(), TestMetaRouteDelete, TestHTTPResponseIsSuccess, TestHTTPResponseJson

### Community 111 - "maria_cacau_backend/utils/__init__.py"
Cohesion: 0.15
Nodes (4): DateFormat, to_datetime(), normalize_decimal(), TestNormalizeDecimal

### Community 114 - "test_handler.py"
Cohesion: 0.18
Nodes (3): api_error(), FakeResponse, read()

### Community 137 - "_run"
Cohesion: 0.33
Nodes (3): connect(), open_sheet(), _run()

### Community 144 - "MetaRepository"
Cohesion: 0.19
Nodes (7): MetaAuthError, MetaNotConfiguredError, MetaRejectedError, MetaUnavailableError, MetaRepository, _post(), TestMetaRepositoryTestMode

## Knowledge Gaps
- **1 isolated node(s):** `maria-cacau-backend`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 1029 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **59 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `GoogleSheetsDataSource` connect `GoogleSheetsDataSource` to `maria_cacau_backend/data_source/__init__.py`, `TestUpdateOrder`, `test_google_sheets.py`, `RecordingVM`, `_google_sheets.py`, `TestFetch`?**
  _High betweenness centrality (0.037) - this node is a cross-community bridge._
- **Are the 11 inferred relationships involving `ViaCepGetSpy` (e.g. with `viacep()` and `TestViaCepRepositoryCall`) actually correct?**
  _`ViaCepGetSpy` has 11 INFERRED edges - model-reasoned connections that need verification._
- **What connects `maria-cacau-backend` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `MetaCredentials` be split into smaller, more focused modules?**
  _Cohesion score 0.13054187192118227 - nodes in this community are weakly interconnected._
- **Why does `ViaCepGetSpy` connect `ViaCepGetSpy` to `test_server.py`, `address/test_repository.py`, `ViaCepRepository`, `address/service.py`, `conftest.py`, `TestViaCepRepositoryTransport`?**
  _High betweenness centrality (0.031) - this node is a cross-community bridge._
- **Are the 5 inferred relationships involving `SheetBuilder` (e.g. with `TestFetch` and `TestFetch`) actually correct?**
  _`SheetBuilder` has 5 INFERRED edges - model-reasoned connections that need verification._
- **Should `maria_cacau_backend/data_source/__init__.py` be split into smaller, more focused modules?**
  _Cohesion score 0.14153846153846153 - nodes in this community are weakly interconnected._