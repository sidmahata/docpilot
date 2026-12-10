from docpilot.chunker import chunk_markdown

DOC = """# Eloquent

- [Introduction](#introduction)

<a name="introduction"></a>
## Introduction

Eloquent is an ORM.

<a name="defining-models"></a>
### Defining Models

Run make:model.

```php
# not a heading: this line is inside a code fence
$flight = new Flight;
```

## Introduction

A second section with the same heading.

## Logo

![Laravel logo](data:image/png;base64,iVBORw0KGgoAAAANSUhEUg==)
"""


def chunks_by_anchor():
    return {c.anchor: c for c in chunk_markdown(DOC, "eloquent")}


def test_one_chunk_per_heading_and_the_table_of_contents_is_skipped():
    assert list(chunks_by_anchor()) == [
        "introduction",
        "defining-models",
        "introduction-2",
        "logo",
    ]


def test_every_chunk_knows_its_doc_title_and_heading_path():
    chunk = chunks_by_anchor()["defining-models"]
    assert chunk.doc == "eloquent"
    assert chunk.title == "Eloquent"
    assert chunk.heading_path == ("Introduction", "Defining Models")


def test_a_hash_line_inside_a_code_fence_is_not_a_heading():
    content = chunks_by_anchor()["defining-models"].content
    assert "# not a heading" in content
    assert "$flight = new Flight;" in content


def test_a_repeated_heading_gets_a_numbered_anchor():
    assert "same heading" in chunks_by_anchor()["introduction-2"].content


def test_a_base64_image_is_replaced_by_its_alt_text():
    content = chunks_by_anchor()["logo"].content
    assert content == "[image: Laravel logo]"
    assert "base64" not in content


def test_url_joins_the_base_url_doc_and_anchor():
    chunk = chunks_by_anchor()["defining-models"]
    assert chunk.url("https://laravel.com/docs/master") == (
        "https://laravel.com/docs/master/eloquent#defining-models"
    )
