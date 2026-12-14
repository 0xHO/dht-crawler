# Text Search

Text search is implemented over the crawled metadata in MySQL. This fork exposes no content query API yet (the HTTP server serves only operational endpoints), so the syntax below documents the search layer itself rather than a public endpoint.

## Quotes

Unquoted search terms will match any record containing all the terms, in any order. Terms (and parts of terms) can be enclosed in quotes to specify that they must appear in the order specified. For example, searching for `"fat cats and sad rats"` will return results that contain this exact phrase, whereas searching for `fat cats and sad rats` might return results that contain the phrase "rats and fat, sad cats".

A common pattern would be searching for a quoted movie title along with an unquoted year, e.g. `"steamboat willie" 1928`.

## Followed By Operator

The `.` character is an alternative way of specifying word order. For example, searching for `apple . orange` will return results that contain `apple` followed by `orange`.

## OR Operator

The `|` character is an OR operator. Search will return results that contain either term on either side of the `|`. For example, searching for `apple | orange` will return results that contain either `apple` or `orange`.

## AND Operator

The `&` character is an explicit AND operator. Bare terms are already ANDed together, but `&` is useful to make the intent explicit inside parentheses or alongside `|`, for example `(apple & banana) | orange`.

## Negation Operator

The `!` character is a negation operator. Search will return results that do not contain the term following the `!`. For example, searching for `orange !apple` will return results that contain `orange` _and_ do not contain `apple`.

## Wildcard Suffix

The `*` character can be used as a wildcard suffix. Search will return results that start with the term preceding the `*`. For example, searching for `appl*` will return results that start with `appl`, such as `apple`, `application`, `appliance`, etc.

Note that wildcards can only be used as a suffix, not a prefix or infix.

## Parentheses

Parentheses can be used to control operator precedence. For example, searching for `"banana split" | (apple !toffee)` will return results that either contain the phrase "banana split", or contain the word "apple", but not the word "toffee".

## Normalisation

Search text is case-insensitive. Any punctuation characters not mentioned above are treated as whitespace. The search index along with search terms are normalised to ascii characters (meaning searches for `cafe` will match records containing "café", and vice versa). CJK text is transliterated character by character (e.g. `给我` becomes `Gei Wo`), so many simplified/traditional pairs happen to match (both `繁体` and `繁體` become `Fan Ti`) - but that is a side effect of the transliteration table, not a guarantee that every variant pair is interchangeable.

## Syntax validation

The search query parser is forgiving: any string is valid text search input, and the parser will make a best effort to apply the syntax described above to any input string. For example if you search for `"Steamboat Willie` (forgetting to close the quotes), the search query parser will still consider this to be a quoted phrase.

## How search is implemented

**DHTCrawler** stores its search index in MySQL, using InnoDB FULLTEXT indexes.

- The searchable text of each record is written to a `tsv` column, which is indexed by a FULLTEXT index (e.g. `content_tsv_idx` on the `content` table).
- Search queries are translated to MySQL boolean-mode full-text queries, using `MATCH (tsv) AGAINST (? IN BOOLEAN MODE)`. The `+` (required), `-` (excluded), `*` (prefix wildcard) and quoted-phrase forms are supported; an OR is compiled into multiple `MATCH` clauses combined with SQL `OR`, and relevance ranking uses `IN NATURAL LANGUAGE MODE`.
- Search terms are normalised by **DHTCrawler**'s own tokenizer before being passed to MySQL, so that punctuation is treated as whitespace and text is normalised to ASCII (see [Normalisation](#normalisation) above).

> **Note**
>
> MySQL's default full-text tokenizer settings are not suitable for **DHTCrawler**. The database server must therefore be started with:
>
> - `innodb_ft_min_token_size=1` - MySQL's default is `3`, which means single-character tokens (important for CJK text) would never be indexed.
> - `innodb_ft_enable_stopword=0` - MySQL's default is `1`, which excludes a built-in list of English stopwords such as "the" and "in" from the index, making them unsearchable.

The [docker-compose example](../setup/installation.md#docker) includes these options in the `command` section of the `mysql` service. If you run your own MySQL server you'll need to set them there too, for example in `/etc/mysql/conf.d/dhtcrawler.cnf`:

```ini
[mysqld]
innodb_ft_min_token_size=1
innodb_ft_enable_stopword=0
```

> **Warning**
>
> Changing these options requires the FULLTEXT indexes to be rebuilt in order to take effect on existing data. If you change them after **DHTCrawler** has already indexed content, you should drop and recreate the FULLTEXT indexes (or re-index the affected content).
