import logging
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from app.core.config import settings

log = logging.getLogger("pgp.database")

engine = create_engine(settings.DATABASE_URL, pool_pre_ping=True)

Sessionlocal = sessionmaker(bind=engine)


class Base(DeclarativeBase):
    pass


def asegurar_esquema() -> None:
    """Crea tablas/columnas recientes si faltan (p. ej. Render + Supabase sin correr Alembic al desplegar)."""
    try:
        inspector = inspect(engine)
        sentencias: list[str] = []

        if inspector.has_table("equipos") and not inspector.has_table("predicciones_ml"):
            sentencias.extend([
                """
                CREATE TABLE IF NOT EXISTS predicciones_ml (
                    id SERIAL PRIMARY KEY,
                    equipo_id INTEGER NOT NULL REFERENCES equipos(id),
                    timestamp TIMESTAMPTZ NOT NULL DEFAULT now(),
                    clase_predicha VARCHAR(50),
                    probabilidad NUMERIC(5, 4),
                    riesgo_falla NUMERIC(5, 4),
                    horizonte_estimado_min INTEGER,
                    modelo_version VARCHAR(20)
                )
                """,
                "CREATE INDEX IF NOT EXISTS ix_predicciones_ml_equipo_id ON predicciones_ml (equipo_id)",
                "CREATE INDEX IF NOT EXISTS ix_predicciones_ml_timestamp ON predicciones_ml (timestamp)",
                "CREATE INDEX IF NOT EXISTS ix_predicciones_ml_equipo_timestamp ON predicciones_ml (equipo_id, timestamp)",
            ])

        if inspector.has_table("incidencias"):
            sentencias.extend([
                "ALTER TABLE incidencias ADD COLUMN IF NOT EXISTS reconocida_por VARCHAR(150)",
                "ALTER TABLE incidencias ADD COLUMN IF NOT EXISTS reconocida_en TIMESTAMPTZ",
                "ALTER TABLE incidencias ADD COLUMN IF NOT EXISTS resuelta_por VARCHAR(150)",
                "ALTER TABLE incidencias ADD COLUMN IF NOT EXISTS resuelta_en TIMESTAMPTZ",
                "ALTER TABLE incidencias ADD COLUMN IF NOT EXISTS nota_resolucion VARCHAR(500)",
            ])

        if sentencias:
            with engine.begin() as conn:
                for sql in sentencias:
                    conn.execute(text(sql))
            log.info("Esquema de base de datos verificado/actualizado")
    except Exception as exc:
        log.warning("No se pudo verificar esquema al iniciar: %s", exc)


def get_db():
    db = Sessionlocal()
    try:
        yield db
    finally:
        db.close()
