{
    sub(/^[[:space:]]+/, "")
    sub(/[[:space:]]+$/, "")
    if (!length($0)) next
    if (++lines == 1 && $0 == "Changed database context to '" db "'.") next
    print
}
