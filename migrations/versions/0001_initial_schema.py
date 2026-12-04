"""Initial schema for devices, attendance, raw events, and commands.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-04
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "devices",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("serial_number", sa.String(length=128), nullable=False),
        sa.Column("device_name", sa.String(length=255), nullable=True),
        sa.Column("model", sa.String(length=128), nullable=True),
        sa.Column("location_name", sa.String(length=255), nullable=True),
        sa.Column("status", sa.String(length=32), server_default="UNKNOWN", nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "registered_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("firmware_version", sa.String(length=128), nullable=True),
        sa.Column("protocol", sa.String(length=64), server_default="adms", nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("last_heartbeat_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_attendance_sync_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("total_punches_received", sa.Integer(), server_default="0", nullable=False),
        sa.Column("failed_request_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("last_error_message", sa.Text(), nullable=True),
        sa.Column("last_error_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("device_credential_hash", sa.String(length=255), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("serial_number"),
    )
    op.create_index("ix_devices_serial_number", "devices", ["serial_number"])
    op.create_index("ix_devices_location_name", "devices", ["location_name"])

    op.create_table(
        "attendance_records",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("device_id", sa.Integer(), nullable=False),
        sa.Column("employee_code", sa.String(length=64), nullable=False),
        sa.Column("punch_datetime", sa.DateTime(timezone=True), nullable=False),
        sa.Column("punch_timezone", sa.String(length=64), nullable=True),
        sa.Column("punch_type", sa.String(length=32), server_default="UNKNOWN", nullable=False),
        sa.Column(
            "verification_type",
            sa.String(length=32),
            server_default="UNKNOWN",
            nullable=False,
        ),
        sa.Column("raw_record", sa.Text(), nullable=True),
        sa.Column("normalized_json", sa.JSON(), nullable=True),
        sa.Column(
            "received_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("external_record_id", sa.String(length=128), nullable=True),
        sa.Column("deduplication_key", sa.String(length=512), nullable=False),
        sa.ForeignKeyConstraint(["device_id"], ["devices.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("deduplication_key", name="uq_attendance_deduplication_key"),
    )
    op.create_index("ix_attendance_records_device_id", "attendance_records", ["device_id"])
    op.create_index("ix_attendance_records_employee_code", "attendance_records", ["employee_code"])
    op.create_index(
        "ix_attendance_records_punch_datetime",
        "attendance_records",
        ["punch_datetime"],
    )
    op.create_index(
        "ix_attendance_records_external_record_id",
        "attendance_records",
        ["external_record_id"],
    )
    op.create_index(
        "ix_attendance_records_deduplication_key",
        "attendance_records",
        ["deduplication_key"],
    )

    op.create_table(
        "raw_device_events",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("device_id", sa.Integer(), nullable=True),
        sa.Column("serial_number", sa.String(length=128), nullable=True),
        sa.Column("request_method", sa.String(length=16), nullable=False),
        sa.Column("request_path", sa.String(length=512), nullable=False),
        sa.Column("query_string", sa.Text(), nullable=True),
        sa.Column("headers", sa.JSON(), nullable=True),
        sa.Column("raw_payload", sa.Text(), nullable=True),
        sa.Column(
            "received_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "processing_status",
            sa.String(length=32),
            server_default="RECEIVED",
            nullable=False,
        ),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("response_body", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["device_id"], ["devices.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_raw_device_events_device_id", "raw_device_events", ["device_id"])
    op.create_index(
        "ix_raw_device_events_serial_number",
        "raw_device_events",
        ["serial_number"],
    )
    op.create_index("ix_raw_device_events_received_at", "raw_device_events", ["received_at"])

    op.create_table(
        "device_commands",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("device_id", sa.Integer(), nullable=False),
        sa.Column("command_type", sa.String(length=64), nullable=False),
        sa.Column("command_payload", sa.JSON(), nullable=True),
        sa.Column("protocol_command", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=32), server_default="PENDING", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("response_payload", sa.Text(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["device_id"], ["devices.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_device_commands_device_id", "device_commands", ["device_id"])
    op.create_index("ix_device_commands_command_type", "device_commands", ["command_type"])
    op.create_index("ix_device_commands_status", "device_commands", ["status"])


def downgrade() -> None:
    op.drop_table("device_commands")
    op.drop_table("raw_device_events")
    op.drop_table("attendance_records")
    op.drop_table("devices")
