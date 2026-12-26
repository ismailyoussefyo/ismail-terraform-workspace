# Guard the caller dependency graph even in a standalone workspace checkout.
require 'yaml'
Dir.chdir(File.expand_path('..', __dir__))
jobs = YAML.load_file('.github/workflows/pipeline.yml').fetch('jobs')
stages = %w[dev staging prod]
stages.each_with_index do |stage, index|
  job = jobs.fetch(stage)
  drill = jobs.fetch("demo_#{stage}")
  abort "Unprotected promotion #{stage}" unless job['with']['stage'] == stage &&
    job['uses'].include?('/terraform-promote.yaml@') &&
    job['if'].include?("github.event_name == 'push'") &&
    job['if'].include?("vars.ENABLE_DEPLOYMENTS == 'true'") &&
    !job['if'].match?(/always\(|failure\(|\|\|/) && !job['continue-on-error']
  abort "Missing CI gate" unless Array(job['needs']).include?('gate')
  stages.take(index).each do |required|
    abort "Missing #{required} evidence for #{stage}" unless
      Array(job['needs']).include?(required) &&
      job['if'].include?("needs.#{required}.result == 'success'") &&
      job['if'].include?("needs.#{required}.outputs.verified_run != ''") &&
      job['with']["#{required}_run_id"] == "${{ needs.#{required}.outputs.verified_run }}"
  end
  abort "Unprotected simulation" unless drill['needs'] == (index.zero? ? 'gate' : "demo_#{stages[index-1]}") &&
    drill['uses'].include?('/terraform-drill.yaml@') && !drill.key?('secrets')
end
puts 'Verified dev -> staging -> prod dependencies and run ID forwarding.'
