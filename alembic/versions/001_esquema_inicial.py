"""Esquema inicial de base de datos para cms-core-api (API 1)

Revision ID: 001_esquema_inicial
Revises: 
Create Date: 2026-11-27 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '001_esquema_inicial'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Tabla Usuarios
    op.create_table(
        'usuarios',
        sa.Column('usuario_id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('email', sa.String(length=255), nullable=False),
        sa.Column('nombre', sa.String(length=150), nullable=False),
        sa.Column('password_hash', sa.String(length=255), nullable=False),
        sa.Column('rol', sa.String(length=50), server_default='USUARIO', nullable=False),
        sa.Column('activo', sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('usuario_id')
    )
    op.create_index('ix_usuarios_usuario_id', 'usuarios', ['usuario_id'], unique=False)
    op.create_index('ix_usuarios_email', 'usuarios', ['email'], unique=True)

    # 2. Tabla Sitios
    op.create_table(
        'sitios',
        sa.Column('sitio_id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('nombre', sa.String(length=120), nullable=False),
        sa.Column('slug', sa.String(length=120), nullable=False),
        sa.Column('url_destino', sa.String(length=255), nullable=True),
        sa.Column('configuracion', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('sitio_id')
    )
    op.create_index('ix_sitios_sitio_id', 'sitios', ['sitio_id'], unique=False)
    op.create_index('ix_sitios_slug', 'sitios', ['slug'], unique=True)

    # 3. Tabla Categorias
    op.create_table(
        'categorias',
        sa.Column('categoria_id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('sitio_id', sa.Integer(), nullable=False),
        sa.Column('nombre', sa.String(length=120), nullable=False),
        sa.Column('slug', sa.String(length=120), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['sitio_id'], ['sitios.sitio_id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('categoria_id'),
        sa.UniqueConstraint('sitio_id', 'slug', name='uq_categoria_sitio_slug'),
        sa.UniqueConstraint('categoria_id', 'sitio_id', name='uq_categoria_id_sitio_id')
    )
    op.create_index('ix_categorias_categoria_id', 'categorias', ['categoria_id'], unique=False)
    op.create_index('ix_categorias_sitio_id', 'categorias', ['sitio_id'], unique=False)
    op.create_index(
        'uq_categoria_sitio_nombre_normalizado',
        'categorias',
        ['sitio_id', sa.text('lower(trim(nombre))')],
        unique=True
    )

    # 4. Tabla Plantillas
    op.create_table(
        'plantillas',
        sa.Column('plantilla_id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('nombre', sa.String(length=120), nullable=False),
        sa.Column('descripcion', sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint('plantilla_id'),
        sa.UniqueConstraint('nombre', name='uq_plantilla_nombre')
    )
    op.create_index('ix_plantillas_plantilla_id', 'plantillas', ['plantilla_id'], unique=False)

    # 5. Tabla Publicaciones
    op.create_table(
        'publicaciones',
        sa.Column('publicacion_id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('sitio_id', sa.Integer(), nullable=False),
        sa.Column('categoria_id', sa.Integer(), nullable=True),
        sa.Column('plantilla_id', sa.Integer(), nullable=False),
        sa.Column('autor_id', sa.Integer(), nullable=False),
        sa.Column('titulo', sa.String(length=255), nullable=False),
        sa.Column('slug', sa.String(length=255), nullable=False),
        sa.Column('contenido', sa.Text(), nullable=False),
        sa.Column('resumen', sa.Text(), nullable=True),
        sa.Column('imagen_url', sa.String(length=500), nullable=True),
        sa.Column('estado', sa.String(length=50), server_default='BORRADOR', nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('published_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('archived_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['sitio_id'], ['sitios.sitio_id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['plantilla_id'], ['plantillas.plantilla_id'], ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['autor_id'], ['usuarios.usuario_id'], ondelete='RESTRICT'),
        # Clave foránea compuesta hacia categorias(categoria_id, sitio_id)
        sa.ForeignKeyConstraint(
            ['categoria_id', 'sitio_id'],
            ['categorias.categoria_id', 'categorias.sitio_id'],
            name='fk_publicaciones_categoria_sitio',
            ondelete='RESTRICT'
        ),
        # Restricción CHECK de coherencia de estados
        sa.CheckConstraint(
            "((estado = 'BORRADOR' AND published_at IS NULL AND archived_at IS NULL) OR "
            "(estado = 'PUBLICADA' AND published_at IS NOT NULL AND archived_at IS NULL) OR "
            "(estado = 'ARCHIVADA' AND published_at IS NOT NULL AND archived_at IS NOT NULL))",
            name='ck_publicacion_coherencia_estados'
        ),
        sa.PrimaryKeyConstraint('publicacion_id'),
        sa.UniqueConstraint('sitio_id', 'slug', name='uq_publicacion_sitio_slug')
    )
    op.create_index('ix_publicaciones_publicacion_id', 'publicaciones', ['publicacion_id'], unique=False)
    op.create_index('ix_publicaciones_sitio_id', 'publicaciones', ['sitio_id'], unique=False)
    op.create_index('ix_publicaciones_categoria_id', 'publicaciones', ['categoria_id'], unique=False)
    op.create_index('ix_publicaciones_estado', 'publicaciones', ['estado'], unique=False)

    # 6. Tabla Despliegues
    op.create_table(
        'despliegues',
        sa.Column('despliegue_id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('sitio_id', sa.Integer(), nullable=False),
        sa.Column('publicacion_id', sa.Integer(), nullable=True),
        sa.Column('motivo', sa.String(length=50), nullable=False),
        sa.Column('solicitado_por', sa.Integer(), nullable=False),
        sa.Column('estado', sa.String(length=50), server_default='SOLICITADO', nullable=False),
        sa.Column('url_resultado', sa.String(length=500), nullable=True),
        sa.Column('detalle_error', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['sitio_id'], ['sitios.sitio_id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['publicacion_id'], ['publicaciones.publicacion_id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['solicitado_por'], ['usuarios.usuario_id'], ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('despliegue_id')
    )
    op.create_index('ix_despliegues_despliegue_id', 'despliegues', ['despliegue_id'], unique=False)
    op.create_index('ix_despliegues_sitio_id', 'despliegues', ['sitio_id'], unique=False)
    op.create_index('ix_despliegues_estado', 'despliegues', ['estado'], unique=False)

    # 7. Tabla Tokens Revocados (R4)
    op.create_table(
        'tokens_revocados',
        sa.Column('jti', sa.String(length=64), nullable=False),
        sa.Column('usuario_id', sa.Integer(), nullable=False),
        sa.Column('revocado_en', sa.DateTime(timezone=True), nullable=False),
        sa.Column('expira_en', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['usuario_id'], ['usuarios.usuario_id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('jti')
    )
    op.create_index('ix_tokens_revocados_expira_en', 'tokens_revocados', ['expira_en'], unique=False)


def downgrade() -> None:
    op.drop_table('tokens_revocados')
    op.drop_table('despliegues')
    op.drop_table('publicaciones')
    op.drop_table('plantillas')
    op.drop_table('categorias')
    op.drop_table('sitios')
    op.drop_table('usuarios')
