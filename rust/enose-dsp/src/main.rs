use enose_dsp::{moving_average, save_csv};
use std::env;
use std::fs;

fn main() -> Result<(), String> {
    let mut args = env::args().skip(1);
    let input_path = args.next().ok_or_else(|| {
        "usage: enose-dsp <unified.csv> [--filter moving-average] [--window 11] [--output filtered.csv]".to_string()
    })?;
    let mut filter = "none".to_string();
    let mut window = 11usize;
    let mut output_path = None;
    while let Some(argument) = args.next() {
        match argument.as_str() {
            "--filter" => filter = args.next().ok_or("--filter requires a value")?,
            "--window" => {
                window = args.next().ok_or("--window requires a value")?.parse().map_err(|error| format!("invalid window: {error}"))?
            }
            "--output" => output_path = Some(args.next().ok_or("--output requires a path")?),
            _ => return Err(format!("unknown option: {argument}")),
        }
    }
    let content = fs::read_to_string(&input_path).map_err(|error| error.to_string())?;
    let mut axis = Vec::new();
    let mut raw = Vec::new();
    for line in content.lines() {
        let line = line.trim();
        if line.is_empty() || line.starts_with('#') {
            continue;
        }
        let values: Vec<&str> = line.split(',').collect();
        if values.len() < 2 {
            continue;
        }
        let (Ok(x), Ok(y)) = (values[0].trim().parse::<f64>(), values[1].trim().parse::<f64>()) else {
            continue;
        };
        axis.push(x);
        raw.push(y);
    }
    if raw.is_empty() {
        return Err("CSV contains no numeric axis/signal rows".to_string());
    }
    let filtered = match filter.as_str() {
        "none" => raw.clone(),
        "moving-average" => moving_average(&raw, window).map_err(str::to_string)?,
        _ => return Err(format!("unsupported CLI filter: {filter}")),
    };
    if let Some(path) = output_path {
        save_csv(&path, &axis, &raw, &filtered)?;
        println!("saved {} filtered rows to {path}", raw.len());
    } else {
        println!("read {} samples; first channel has {} values; filter={filter}", axis.len(), raw.len());
    }
    Ok(())
}
