# Only inspect parsed syntax. Never evaluate an expression from the supplied file.
expressions <- parse(file = commandArgs(trailingOnly = TRUE)[1], keep.source = TRUE)
locations <- attr(expressions, "srcref")
for (index in seq_along(expressions)) {
    node <- expressions[[index]]
    if (!is.call(node)) next
    op <- as.character(node[[1]])[1]
    name <- NULL
    if (op %in% c("<-", "=", "<<-") && is.call(node[[3]]) &&
        identical(node[[3]][[1]], as.name("function"))) {
        name <- as.character(node[[2]])[1]
    }
    if (op %in% c("setMethod", "setGeneric", "setReplaceMethod") && length(node) >= 2L) {
        name <- as.character(node[[2]])[1]
    }
    if (!is.null(name) && !grepl("[[:cntrl:]]", name)) {
        location <- locations[[index]]
        cat(name, location[1], location[3], sep = "\t")
        cat("\n")
    }
}
