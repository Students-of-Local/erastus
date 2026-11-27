# Renaming the kit

The package, the CLI, the Hermes plugin name, the toolsets (`assist-taxes` and so on), the skill
namespace (`assist:taxes`) and the `ASSIST_HOME` setting all use one token: `assist`.

```
scripts/rename.sh newname           # list the files that change
scripts/rename.sh newname --apply   # replace the token and move src/assist to src/newname
scripts/doctor.sh                   # confirm everything still loads and passes
```

The script replaces whole words only (`assist` to `newname`, `ASSIST` to `NEWNAME`), so words
such as "assistant" are untouched. Prose in this repo avoids using "assist" as a verb so the
rename stays a pure find-and-replace.
