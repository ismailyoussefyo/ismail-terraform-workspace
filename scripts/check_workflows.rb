# Run locally with the shared workflow repository checked out alongside this one.
require 'yaml'
require 'open3'
Dir.chdir(File.expand_path('..', __dir__))
caller_workflow = YAML.load_file('.github/workflows/pipeline.yml')
levels = %w[none read write]
calls = caller_workflow['jobs'].select { |_, job| job.key?('uses') }
abort 'Missing reusable workflow call' unless calls.size == 7
calls.each do |name, job|
  ref, sha = job['uses'].split('@')
  path = ref.delete_prefix('ismailyoussefyo/ismail-github-action/')
  abort name unless path.start_with?('.github/workflows/') && sha.match?(/\A[0-9a-f]{40}\z/)
  yaml, status = Open3.capture2('git', '-C', '../ismail-github-action', 'show', "#{sha}:#{path}")
  abort "Missing pinned workflow for #{name}" unless status.success?
  workflow = YAML.safe_load(yaml)
  contract = (workflow['on'] || workflow[true]).fetch('workflow_call')
  {'inputs'=>'with', 'secrets'=>'secrets'}.each do |spec, key|
    allowed = contract.fetch(spec, {})
    passed = job.fetch(key, {})
    abort "Unexpected #{spec} in #{name}" unless (passed.keys - allowed.keys).empty?
    allowed.each do |k, detail|
      abort "Missing #{k} in #{name}" if detail['required'] && !passed.key?(k)
    end
  end
  grants = job.fetch('permissions', caller_workflow.fetch('permissions'))
  if name.start_with?('demo_')
    abort "Unsafe drill #{name}" unless path.end_with?('/terraform-drill.yaml') &&
      grants == {'contents'=>'read'} && !job.key?('secrets')
  end
  workflow.fetch('jobs').each do |nested, config|
    config.fetch('permissions', workflow.fetch('permissions')).each do |scope, level|
      if levels.index(level) > levels.index(grants.fetch(scope, 'none'))
        abort "#{name} does not grant #{scope}: #{level} required by #{nested}"
      end
    end
  end
  puts "#{name}: OK"
end
