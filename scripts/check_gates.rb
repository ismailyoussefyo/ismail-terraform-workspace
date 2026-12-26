require 'yaml'
w = YAML.load_file('.github/workflows/pipeline.yml')
events = w['on'] || w[true]
%w[push pull_request].each { |e| abort e unless events[e]['branches'] == %w[dev staging main] }
j = w['jobs']
abort 'gate' unless j['gate']['needs'] == %w[ci tests] && j['gate']['if'] == 'always()'
%w[demo deploy].each { |k| abort k unless j[k]['needs'] == %w[gate tests] }
abort 'deploy trigger' unless j['deploy']['if'] == "github.event_name == 'push' && vars.ENABLE_DEPLOYMENTS == 'true'"
abort 'verification' unless j['verified']['needs'] == %w[tests gate demo deploy]
