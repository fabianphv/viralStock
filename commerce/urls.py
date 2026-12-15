from django.urls import path

from . import decision_views, history_views, owner_views, public_market_views, views

urlpatterns = [
    path("negocios/radar/", views.radar, name="radar"),
    path("negocios/radar/rss/<int:pk>/favorito/", views.rss_favorite, name="rss-favorite"),
    path("negocios/radar/<int:pk>/", views.trend_detail, name="trend-detail"),
    path("negocios/oportunidades/", views.opportunity_search, name="opportunities"),
    path("negocios/cotizaciones/nueva/", views.quote_new, name="quote-new"),
    path("negocios/cotizaciones/compra/<int:retail_pk>/", views.quote_new, name="quote-retail"),
    path("negocios/cotizaciones/referencia/<int:reference_pk>/", views.quote_new, name="quote-reference"),
    path("negocios/cotizaciones/<int:pk>/", views.quote_detail, name="quote-detail"),
    path("ahorro/supermercados/", views.supermarkets, name="supermarkets"),
    path("ahorro/supermercados/historico/", history_views.history, name="retail-history"),
    path("ahorro/mayoristas/", public_market_views.wholesale_prices, name="wholesale"),
    path("negocios/demanda-publica/", public_market_views.public_demand, name="public-demand"),
    path("negocios/escenarios-de-mercado/", decision_views.decision_engine, name="market-decisions"),
    path("cuenta/alertas/", views.alerts, name="alerts"),
    path("cuenta/alertas/<int:pk>/leer/", views.read_alert, name="read-alert"),
    path("cuenta/fuentes/", owner_views.sources, name="sources"),
    path("cuenta/fuentes/mercadolibre/retorno/", owner_views.meli_callback, name="meli-callback"),
]

