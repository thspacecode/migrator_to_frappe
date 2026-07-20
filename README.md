## Migrator To Frappe

### Installation

You can install this app using the [bench](https://github.com/frappe/bench) CLI:

```bash
cd $PATH_TO_YOUR_BENCH
bench get-app $URL_OF_THIS_REPO --branch main
bench install-app migrator_to_frappe
```

### Helper

* Extract Helper Abstract Class
  * Params
    * Sort by
    * Chunk
    * Limit

### Usage

* This importer is design to use in code level
* Create your migrator app
* Structure
  * migrator
    * <source_table_name>
      * extract_<source_table_name>.py
      * transform_<source_table_name>.py
        * clean
        * patch
      * load_<target_name>.py
      * load_<target_name>.py
      * __init__.py


### Scope

* Extract
  * Just load data from source
* Transform
  * Clean data
  * Map data
* Load
  * From data frame to document
  * Upsert operation
