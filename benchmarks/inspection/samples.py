"""Generate the paired extracts once in the frozen study environment."""
from .prepare import HERE


def generate():
    import ds_workbench as ds
    from . import team_checks as team

    for topic, task in [("roster", "join"), ("delivery", "refresh"), ("review", "review")]:
        for module, alias, key in [(ds, "ds", "wb"), (team, "team", "py")]:
            result = module.preview(topic)
            call = f'{alias}.preview("{topic}")'
            if key == "wb":
                call += ".table"
                result = result.table
            if topic == "review":
                if key == "wb":
                    result = result.value
                text = "\n".join(f"{name}    {value:.5g}" if isinstance(value, float) else f"{name}    {value}"
                                 for name, value in result.items())
            else:
                fields = (["missing", "repeated", "wrong_arm", "affected"] if task == "join" else
                          ["open", "source_only", "lag_only", "both", "covered"])
                text = "\n".join(line.rstrip() for line in result[fields].rename_axis("arm").to_string().splitlines())
            yield task+"-"+key+".txt", call+"\n"+text+"\n"


if __name__ == "__main__":
    for name, text in generate():
        (HERE/"samples"/name).write_text(text)
