def test_normalize_requirements():
    requirement = ExtractedRequirement(
        name="Mémoire vive",
        operator="=>",
        value="64Go",
        source=RequirementSource(
            block_id="blk_1",
            table_id=None,
            section_id="sec_1",
            page_start=1,
            page_end=1,
            text="Mémoire vive : 64Go",
        ),
    )

    product = ExtractedProduct(
        name="Serveur rackable",
        source_section_id="sec_1",
        page_start=1,
        page_end=2,
        requirements=[requirement],
    )

    normalized_products = normalize_requirements([product])

    normalized_requirement = normalized_products[0].requirements[0]

    assert normalized_requirement.name == "RAM"
    assert normalized_requirement.operator == ">="
    assert normalized_requirement.value == "64 GB"