"""数据库迁移脚本"""

import argparse
import sys

from moderation_service.infrastructure.database import DatabaseManager
from moderation_service.utils.config import settings


def create_tables() -> None:
    """创建所有数据库表"""
    print(f"Creating tables in database: {settings.database_url}")
    db_manager = DatabaseManager(settings.database_url, async_mode=False)
    db_manager.create_tables_sync()
    print("✓ Tables created successfully")


def drop_tables() -> None:
    """删除所有数据库表"""
    print(f"Dropping tables in database: {settings.database_url}")
    response = input("Are you sure you want to drop all tables? (yes/no): ")
    if response.lower() != "yes":
        print("Operation cancelled")
        return

    db_manager = DatabaseManager(settings.database_url, async_mode=False)
    db_manager.drop_tables_sync()
    print("✓ Tables dropped successfully")


def main() -> None:
    """主函数"""
    parser = argparse.ArgumentParser(description="Database migration tool")
    parser.add_argument(
        "action",
        choices=["create", "drop"],
        help="Action to perform: create or drop tables",
    )

    args = parser.parse_args()

    try:
        if args.action == "create":
            create_tables()
        elif args.action == "drop":
            drop_tables()
    except Exception as e:
        print(f"✗ Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
