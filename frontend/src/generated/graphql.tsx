import { gql } from '@apollo/client';
import * as Apollo from '@apollo/client';
export type Maybe<T> = T | null;
export type InputMaybe<T> = Maybe<T>;
export type Exact<T extends { [key: string]: unknown }> = { [K in keyof T]: T[K] };
export type MakeOptional<T, K extends keyof T> = Omit<T, K> & { [SubKey in K]?: Maybe<T[SubKey]> };
export type MakeMaybe<T, K extends keyof T> = Omit<T, K> & { [SubKey in K]: Maybe<T[SubKey]> };
export type MakeEmpty<T extends { [key: string]: unknown }, K extends keyof T> = { [_ in K]?: never };
export type Incremental<T> = T | { [P in keyof T]?: P extends ' $fragmentName' | '__typename' ? T[P] : never };
const defaultOptions = {} as const;
/** All built-in and custom scalars, mapped to their actual values */
export type Scalars = {
  ID: { input: string; output: string; }
  String: { input: string; output: string; }
  Boolean: { input: boolean; output: boolean; }
  Int: { input: number; output: number; }
  Float: { input: number; output: number; }
  JSONScalar: { input: any; output: any; }
};

export type ArtifactEntry = {
  __typename?: 'ArtifactEntry';
  info: ArtifactInfo;
  name: Scalars['String']['output'];
};

export type ArtifactInfo = {
  __typename?: 'ArtifactInfo';
  path: Scalars['String']['output'];
  size: Scalars['Int']['output'];
  type: Scalars['String']['output'];
};

export type Mutation = {
  __typename?: 'Mutation';
  runDynamicPipeline: PipelineRunPayload;
};


export type MutationRunDynamicPipelineArgs = {
  input: PipelineRunInput;
};

export type ParamDefinition = {
  __typename?: 'ParamDefinition';
  default?: Maybe<Scalars['JSONScalar']['output']>;
  description: Scalars['String']['output'];
  name: Scalars['String']['output'];
  required: Scalars['Boolean']['output'];
  type: Scalars['String']['output'];
};

export type PipelineDefinition = {
  __typename?: 'PipelineDefinition';
  description: Scalars['String']['output'];
  id: Scalars['String']['output'];
  name: Scalars['String']['output'];
  params: Array<ParamDefinition>;
  steps: Array<StepConfig>;
};

export type PipelineResultPayload = {
  __typename?: 'PipelineResultPayload';
  artifacts: Array<ArtifactEntry>;
  createdAt?: Maybe<Scalars['String']['output']>;
  error?: Maybe<Scalars['String']['output']>;
  params?: Maybe<Scalars['JSONScalar']['output']>;
  pipelineId: Scalars['String']['output'];
  status: Scalars['String']['output'];
  steps: Array<StepProgressPayload>;
  taskId: Scalars['String']['output'];
};

export type PipelineRunInput = {
  basePipeline: Scalars['String']['input'];
  contentSummary?: Scalars['Boolean']['input'];
  languageModel?: Scalars['String']['input'];
  overwriteExisting?: Scalars['Boolean']['input'];
  qaGeneration?: Scalars['Boolean']['input'];
  sectionSummaries?: Scalars['Boolean']['input'];
  sections?: Scalars['Boolean']['input'];
  structuredOverview?: Scalars['Boolean']['input'];
  url: Scalars['String']['input'];
  whisperModel?: Scalars['String']['input'];
};

export type PipelineRunPayload = {
  __typename?: 'PipelineRunPayload';
  status: Scalars['String']['output'];
  taskId: Scalars['String']['output'];
};

export type Query = {
  __typename?: 'Query';
  pipeline?: Maybe<PipelineDefinition>;
  pipelineStatus: Array<PipelineResultPayload>;
  pipelines: Array<PipelineDefinition>;
};


export type QueryPipelineArgs = {
  id: Scalars['String']['input'];
};


export type QueryPipelineStatusArgs = {
  taskId?: InputMaybe<Scalars['String']['input']>;
};

export type StepConfig = {
  __typename?: 'StepConfig';
  dependsOn: Array<Scalars['String']['output']>;
  failOnError: Scalars['Boolean']['output'];
  name: Scalars['String']['output'];
  plugin: Scalars['String']['output'];
};

export type StepProgressPayload = {
  __typename?: 'StepProgressPayload';
  artifacts: Array<ArtifactEntry>;
  endTime?: Maybe<Scalars['Float']['output']>;
  error?: Maybe<Scalars['String']['output']>;
  name: Scalars['String']['output'];
  plugin: Scalars['String']['output'];
  startTime?: Maybe<Scalars['Float']['output']>;
  status: Scalars['String']['output'];
};

export type RunPipelineMutationVariables = Exact<{
  input: PipelineRunInput;
}>;


export type RunPipelineMutation = { __typename?: 'Mutation', runDynamicPipeline: { __typename?: 'PipelineRunPayload', taskId: string, status: string } };

export type PipelineStatusQueryVariables = Exact<{
  taskId: Scalars['String']['input'];
}>;


export type PipelineStatusQuery = { __typename?: 'Query', pipelineStatus: Array<{ __typename?: 'PipelineResultPayload', taskId: string, pipelineId: string, createdAt?: string | null, status: string, error?: string | null, steps: Array<{ __typename?: 'StepProgressPayload', name: string, plugin: string, status: string, startTime?: number | null, endTime?: number | null, error?: string | null, artifacts: Array<{ __typename?: 'ArtifactEntry', name: string, info: { __typename?: 'ArtifactInfo', path: string, type: string, size: number } }> }> }> };


export const RunPipelineDocument = gql`
    mutation RunPipeline($input: PipelineRunInput!) {
  runDynamicPipeline(input: $input) {
    taskId
    status
  }
}
    `;
export type RunPipelineMutationFn = Apollo.MutationFunction<RunPipelineMutation, RunPipelineMutationVariables>;

/**
 * __useRunPipelineMutation__
 *
 * To run a mutation, you first call `useRunPipelineMutation` within a React component and pass it any options that fit your needs.
 * When your component renders, `useRunPipelineMutation` returns a tuple that includes:
 * - A mutate function that you can call at any time to execute the mutation
 * - An object with fields that represent the current status of the mutation's execution
 *
 * @param baseOptions options that will be passed into the mutation, supported options are listed on: https://www.apollographql.com/docs/react/api/react-hooks/#options-2;
 *
 * @example
 * const [runPipelineMutation, { data, loading, error }] = useRunPipelineMutation({
 *   variables: {
 *      input: // value for 'input'
 *   },
 * });
 */
export function useRunPipelineMutation(baseOptions?: Apollo.MutationHookOptions<RunPipelineMutation, RunPipelineMutationVariables>) {
        const options = {...defaultOptions, ...baseOptions}
        return Apollo.useMutation<RunPipelineMutation, RunPipelineMutationVariables>(RunPipelineDocument, options);
      }
export type RunPipelineMutationHookResult = ReturnType<typeof useRunPipelineMutation>;
export type RunPipelineMutationResult = Apollo.MutationResult<RunPipelineMutation>;
export type RunPipelineMutationOptions = Apollo.BaseMutationOptions<RunPipelineMutation, RunPipelineMutationVariables>;
export const PipelineStatusDocument = gql`
    query PipelineStatus($taskId: String!) {
  pipelineStatus(taskId: $taskId) {
    taskId
    pipelineId
    createdAt
    status
    error
    steps {
      name
      plugin
      status
      startTime
      endTime
      error
      artifacts {
        name
        info {
          path
          type
          size
        }
      }
    }
  }
}
    `;

/**
 * __usePipelineStatusQuery__
 *
 * To run a query within a React component, call `usePipelineStatusQuery` and pass it any options that fit your needs.
 * When your component renders, `usePipelineStatusQuery` returns an object from Apollo Client that contains loading, error, and data properties
 * you can use to render your UI.
 *
 * @param baseOptions options that will be passed into the query, supported options are listed on: https://www.apollographql.com/docs/react/api/react-hooks/#options;
 *
 * @example
 * const { data, loading, error } = usePipelineStatusQuery({
 *   variables: {
 *      taskId: // value for 'taskId'
 *   },
 * });
 */
export function usePipelineStatusQuery(baseOptions: Apollo.QueryHookOptions<PipelineStatusQuery, PipelineStatusQueryVariables> & ({ variables: PipelineStatusQueryVariables; skip?: boolean; } | { skip: boolean; }) ) {
        const options = {...defaultOptions, ...baseOptions}
        return Apollo.useQuery<PipelineStatusQuery, PipelineStatusQueryVariables>(PipelineStatusDocument, options);
      }
export function usePipelineStatusLazyQuery(baseOptions?: Apollo.LazyQueryHookOptions<PipelineStatusQuery, PipelineStatusQueryVariables>) {
          const options = {...defaultOptions, ...baseOptions}
          return Apollo.useLazyQuery<PipelineStatusQuery, PipelineStatusQueryVariables>(PipelineStatusDocument, options);
        }
export function usePipelineStatusSuspenseQuery(baseOptions?: Apollo.SkipToken | Apollo.SuspenseQueryHookOptions<PipelineStatusQuery, PipelineStatusQueryVariables>) {
          const options = baseOptions === Apollo.skipToken ? baseOptions : {...defaultOptions, ...baseOptions}
          return Apollo.useSuspenseQuery<PipelineStatusQuery, PipelineStatusQueryVariables>(PipelineStatusDocument, options);
        }
export type PipelineStatusQueryHookResult = ReturnType<typeof usePipelineStatusQuery>;
export type PipelineStatusLazyQueryHookResult = ReturnType<typeof usePipelineStatusLazyQuery>;
export type PipelineStatusSuspenseQueryHookResult = ReturnType<typeof usePipelineStatusSuspenseQuery>;
export type PipelineStatusQueryResult = Apollo.QueryResult<PipelineStatusQuery, PipelineStatusQueryVariables>;