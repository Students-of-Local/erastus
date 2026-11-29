# Renaming the kit

The package, the CLI, the Hermes plugin name, the toolsets (`erastus-taxes` and so on), the skill
namespace (`erastus:taxes`) and the `ERASTUS_HOME` setting all use one token: `erastus`.

```
scripts/rename.sh newname           # list the files that change
scripts/rename.sh newname --apply   # replace the token and move src/erastus to src/newname
scripts/doctor.sh                   # confirm everything still loads and passes
```

The script replaces whole words and `ERASTUS_` environment variable prefixes (`erastus` to
`newname`, `ERASTUS` to `NEWNAME`). Display prose that uses the capitalized name `Erastus` is
separate from the package token.
