# Base R only. Run in the directory containing the four input CSVs with
# Rscript --vanilla /path/to/reference.R . No Python, product reports or network.
options(digits=17)
read_table <- function(name) read.csv(paste0(name, ".csv"), colClasses="character",
                                      na.strings=NULL, check.names=FALSE)
design <- read_table("design")
original <- read_table("original")
current <- read_table("current")
outcomes <- read_table("outcomes")
stopifnot(!anyDuplicated(design$id), nrow(design) > 0)

analyse <- function(index) {
  d <- design[index, ]
  ref <- original[original$id == d$id, ]
  log <- current[current$id == d$id, ]
  tab <- outcomes[outcomes$id == d$id, ]
  a <- d$control
  b <- d$treated
  result <- data.frame(id=d$id, status="invalid", blocker="", action="", direction="",
                       effect=NA_real_, se=NA_real_, low=NA_real_, high=NA_real_,
                       p=NA_real_, allocation_p=NA_real_, missing=NA_integer_,
                       unexpected=NA_integer_, wrong=NA_integer_)
  block <- function(reason) {
    within(result, {status <- "not_identified"; blocker <- reason})
  }
  stopifnot(!anyDuplicated(ref$unit), nrow(ref) == as.integer(d$units),
            setequal(unique(ref$arm), c(a, b)))
  if (anyDuplicated(log$unit) || anyDuplicated(tab$unit)) return(result)
  joined <- merge(log, tab, by="unit", all=TRUE, suffixes=c(".log", ".table"))
  result$missing <- sum(is.na(joined$arm.table))
  result$unexpected <- sum(is.na(joined$arm.log))
  result$wrong <- sum(joined$arm.table != joined$arm.log, na.rm=TRUE)
  if (nrow(merge(ref, log, by=c("unit", "arm"))) != nrow(ref) || nrow(log) != nrow(ref)) {
    return(block("assignment_log_changed"))
  }
  if (result$missing + result$unexpected + result$wrong > 0) return(block("assignment_mismatch"))
  y <- as.numeric(tab$metric)
  if (d$kind == "binary" && !all(na.omit(y) %in% c(0, 1))) return(result)
  split <- as.numeric(d$share)
  n <- nrow(tab)
  m <- sum(tab$arm == b)
  result$allocation_p <- if (min(n*split, n*(1-split)) < 5) {
    binom.test(m, n, p=split)$p.value
  } else {
    chisq.test(c(m, n-m), p=c(split, 1-split), correct=FALSE)$p.value
  }
  if (result$allocation_p < .001) return(block("sample_ratio_mismatch"))
  if (anyNA(y)) return(block("missing_outcome"))

  # Subtract a common origin before taking any moments to avoid cancellation.
  if (d$kind == "continuous") y <- y - y[1]
  x <- y[tab$arm == b]
  z <- y[tab$arm == a]
  if (d$kind == "continuous" && var(x) + var(z) == 0) return(result)
  delta <- mean(x) - mean(z)
  result$effect <- delta
  result$se <- sqrt(var(x) / length(x) + var(z) / length(z))
  if (d$kind == "binary") {
    counts <- rbind(c(sum(x), sum(1-x)), c(sum(z), sum(1-z)))
    result$p <- fisher.test(counts, alternative="two.sided", conf.int=FALSE)$p.value
    # Newcombe method 10 from independent R score intervals, no continuity correction.
    score <- function(v) suppressWarnings(prop.test(sum(v), length(v), correct=FALSE)$conf.int)
    u <- score(x)
    v <- score(z)
    result$low <- delta - sqrt((mean(x)-u[1])^2 + (mean(z)-v[2])^2)
    result$high <- delta + sqrt((mean(x)-u[2])^2 + (mean(z)-v[1])^2)
  } else {
    test <- t.test(x, z, var.equal=FALSE, alternative="two.sided")
    result$p <- test$p.value
    result$low <- test$conf.int[1]
    result$high <- test$conf.int[2]
  }
  positive <- result$low > 0
  negative <- result$high < 0
  if (xor(positive || negative, result$p < .05)) {
    result$status <- "caution"
    return(result)
  }
  result$status <- "valid"
  result$direction <- if (positive) "increase" else if (negative) "decrease" else "unresolved"
  threshold <- as.numeric(d$minimum)
  result$action <- if (result$low >= threshold) "clears" else if (result$high < threshold) "below" else "uncertain"
  result
}

answers <- do.call(rbind, lapply(seq_len(nrow(design)), analyse))
stopifnot(nrow(answers) == nrow(design), !file.exists("reference.csv"))
write.csv(answers, "reference.csv", row.names=FALSE, na="")
