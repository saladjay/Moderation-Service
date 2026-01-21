"""数据库模块使用示例"""

from moderation_service.infrastructure.database import DatabaseManager, SampleRepository
from moderation_service.utils.config import settings


def main():
    """主函数"""
    # 1. 创建数据库管理器
    print("1. 初始化数据库管理器...")
    db_manager = DatabaseManager(settings.database_url, async_mode=False)

    # 2. 创建表（首次运行时需要）
    print("2. 创建数据库表...")
    try:
        db_manager.create_tables_sync()
        print("   ✓ 表创建成功")
    except Exception as e:
        print(f"   ℹ 表可能已存在: {e}")

    # 3. 创建样本仓库
    print("\n3. 创建样本仓库...")
    repository = SampleRepository(db_manager)

    # 4. 插入样本
    print("\n4. 插入审核样本...")
    sample_id = repository.insert_sample_sync(
        text="你好，很高兴认识你！",
        profile_version="v2.0",
        raw_profile={
            "age": 25,
            "gender": "female",
            "persona": "温柔体贴",
            "intimacy_stage": 2,
            "chat_style": "亲切",
            "attachment": "安全型",
        },
        profile_summary="年龄:25\n性别:female\n人设:温柔体贴\n亲密阶段:2\n沟通风格:亲切\n依恋类型:安全型",
        intimacy_score=0.65,
        label="pass",
        embedding_model="text-embedding-3-large",
        embedding_version="v2025_01",
        source="third_party",
        confidence=0.95,
        model_provider="openai",
        model_version="gpt-4",
    )
    print(f"   ✓ 样本插入成功，ID: {sample_id}")

    # 5. 根据 ID 查询样本
    print("\n5. 根据 ID 查询样本...")
    sample = repository.get_sample_by_id_sync(sample_id)
    if sample:
        print(f"   ✓ 找到样本:")
        print(f"     - 文本: {sample['text']}")
        print(f"     - 评分: {sample['intimacy_score']}")
        print(f"     - 标签: {sample['label']}")
        print(f"     - 来源: {sample['source']}")
        print(f"     - 置信度: {sample['confidence']}")

    # 6. 插入更多样本
    print("\n6. 插入更多样本...")
    for i in range(3):
        repository.insert_sample_sync(
            text=f"测试文本 {i + 1}",
            profile_version="v2.0",
            raw_profile={"age": 20 + i, "gender": "male"},
            profile_summary=f"年龄:{20 + i}\n性别:male",
            intimacy_score=0.5 + i * 0.1,
            label="pass" if i % 2 == 0 else "warn",
            embedding_model="text-embedding-3-large",
            embedding_version="v2025_01",
            source="rule" if i % 2 == 0 else "third_party",
        )
    print("   ✓ 批量插入完成")

    # 7. 查询样本列表
    print("\n7. 查询样本列表...")
    samples = repository.query_samples_sync(limit=5)
    print(f"   ✓ 找到 {len(samples)} 个样本:")
    for idx, s in enumerate(samples, 1):
        print(f"     {idx}. {s['text'][:20]}... (评分: {s['intimacy_score']}, 标签: {s['label']})")

    # 8. 按条件过滤查询
    print("\n8. 按条件过滤查询...")
    filtered = repository.query_samples_sync(
        embedding_version="v2025_01", label="pass", limit=10
    )
    print(f"   ✓ 找到 {len(filtered)} 个 pass 标签的样本")

    # 9. 统计样本数量
    print("\n9. 统计样本数量...")
    total = repository.count_samples_sync()
    print(f"   ✓ 总样本数: {total}")

    pass_count = repository.count_samples_sync(label="pass")
    print(f"   ✓ pass 标签样本数: {pass_count}")

    third_party_count = repository.count_samples_sync(source="third_party")
    print(f"   ✓ 第三方来源样本数: {third_party_count}")

    # 10. 分页查询
    print("\n10. 分页查询...")
    page1 = repository.query_samples_sync(limit=2, offset=0)
    page2 = repository.query_samples_sync(limit=2, offset=2)
    print(f"   ✓ 第一页: {len(page1)} 个样本")
    print(f"   ✓ 第二页: {len(page2)} 个样本")

    print("\n✓ 所有操作完成！")


if __name__ == "__main__":
    main()
